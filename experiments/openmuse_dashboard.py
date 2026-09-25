#!/usr/bin/env python3
"""Browser dashboard for OpenMuse EEG/AUX and ACC/GYRO streams.

Install OpenMuse and run this file, then open http://127.0.0.1:8765/.
The dashboard connects to a Muse S Athena, lets the user choose channels, and
saves decoded CSV files only while Capture is running.
"""

from __future__ import annotations

import argparse
import asyncio
import csv
import json
import threading
import time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

EEG_CHANNELS = ["EEG_TP9", "EEG_AF7", "EEG_AF8", "EEG_TP10", "AUX_1", "AUX_2", "AUX_3", "AUX_4"]
IMU_CHANNELS = ["ACC_X", "ACC_Y", "ACC_Z", "GYRO_X", "GYRO_Y", "GYRO_Z"]


class AppState:
    def __init__(self, output_dir: Path) -> None:
        self.lock = threading.Lock()
        self.output_dir = output_dir
        self.address = ""
        self.status = "disconnected"
        self.message = ""
        self.recording = False
        self.stream_thread: threading.Thread | None = None
        self.stop_event = threading.Event()
        self.eeg_file = None
        self.imu_file = None
        self.eeg_writer = None
        self.imu_writer = None
        self.eeg = deque(maxlen=1280)
        self.imu = deque(maxlen=260)

    def start_files(self) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.eeg_file = (self.output_dir / f"muse_eeg_{stamp}.csv").open("w", newline="", encoding="utf-8")
        self.imu_file = (self.output_dir / f"muse_accgyro_{stamp}.csv").open("w", newline="", encoding="utf-8")
        self.eeg_writer = csv.writer(self.eeg_file)
        self.imu_writer = csv.writer(self.imu_file)
        self.eeg_writer.writerow(["unix_time", *EEG_CHANNELS])
        self.imu_writer.writerow(["unix_time", *IMU_CHANNELS])

    def stop_files(self) -> None:
        for f in (self.eeg_file, self.imu_file):
            if f:
                f.close()
        self.eeg_file = self.imu_file = self.eeg_writer = self.imu_writer = None


def run_stream(state: AppState) -> None:
    try:
        import bleak
        import numpy as np
        from OpenMuse.decode import make_timestamps, parse_message
        from OpenMuse.muse import MuseS
        from OpenMuse.utils import get_utc_timestamp
    except ImportError as exc:
        with state.lock:
            state.status, state.message = "error", f"Install OpenMuse: {exc}"
        return

    with state.lock:
        address = state.address
        state.status = "connecting"

    clocks = {
        "EEG": [None, 0, 0, 0],
        "ACCGYRO": [None, 0, 0, 0],
    }

    def receive(_sender, payload: bytearray) -> None:
        message = f"{get_utc_timestamp()}\tdata\t{payload.hex()}"
        try:
            packets = parse_message(message)
        except Exception as exc:
            with state.lock:
                state.message = f"Packet decode error: {exc}"
            return

        for kind, channels, target, rate in (
            ("EEG", EEG_CHANNELS, state.eeg, 256.0),
            ("ACCGYRO", IMU_CHANNELS, state.imu, 52.0),
        ):
            packet_list = packets.get(kind, [])
            if not packet_list:
                continue
            try:
                array, *clocks[kind] = make_timestamps(packet_list, *clocks[kind])
            except Exception as exc:
                with state.lock:
                    state.message = f"{kind} timestamp error: {exc}"
                continue
            if array.size == 0 or array.shape[1] != len(channels) + 1:
                continue

            samples = np.asarray(array[:, 1:], dtype=np.float32)
            now = time.time()
            sample_times = now - np.arange(len(samples) - 1, -1, -1) / rate
            with state.lock:
                if not state.recording:
                    continue
                writer = state.eeg_writer if kind == "EEG" else state.imu_writer
                for values, ts in zip(samples, sample_times):
                    row = [float(ts), *[float(x) for x in values]]
                    target.append(row)
                    if writer:
                        writer.writerow(row)
                output = state.eeg_file if kind == "EEG" else state.imu_file
                if output:
                    output.flush()

    async def connect() -> None:
        try:
            async with bleak.BleakClient(address, timeout=15.0) as client:
                with state.lock:
                    state.message = "BLE connected; configuring preset p1041..."

                # Configure the headset before subscribing to the high-rate data
                # characteristics. OpenMuse's shared connection helper subscribes
                # first; on Athena firmware 3.1.19 the resulting callbacks can keep
                # its post-initialization wait from making progress.
                try:
                    await asyncio.wait_for(
                        MuseS.initialize_device(client, "p1041", verbose=True),
                        timeout=8.0,
                    )
                except TimeoutError:
                    with state.lock:
                        state.message = "Preset command timed out; attempting data subscription"

                for uuid in MuseS.DATA_CHARACTERISTICS:
                    await client.start_notify(uuid, receive)
                with state.lock:
                    state.status = "connected"
                    state.message = "Connected; press Start to capture"
                print("Muse configured. Live data is ready; press Start in the dashboard.")
                while not state.stop_event.is_set() and client.is_connected:
                    await asyncio.sleep(0.1)
                await MuseS.stop_streaming(client)
                for uuid in MuseS.DATA_CHARACTERISTICS:
                    try:
                        await client.stop_notify(uuid)
                    except Exception:
                        pass
                with state.lock:
                    if state.status != "error":
                        state.status = "disconnected"
                        state.message = "Muse disconnected"
                        state.recording = False
                        state.stop_files()
        except Exception as exc:
            with state.lock:
                state.status = "error"
                state.message = f"Connection failed: {exc}"
                state.recording = False
                state.stop_files()

    asyncio.run(connect())


HTML = r"""<!doctype html>
<html><head><meta charset="utf-8"><title>OpenMuse dashboard</title>
<style>body{font:14px system-ui;margin:20px;background:#10151d;color:#eee}button{padding:8px 14px;margin:3px}input{padding:7px;background:#222;color:#eee;border:1px solid #555}.panel{background:#18212c;padding:14px;margin:10px 0;border-radius:8px}label{margin:4px 8px 4px 0;display:inline-block}canvas{width:100%;height:300px;background:#0b1016;border:1px solid #374554}.muted{color:#9fb0c0}#status{font-weight:bold}</style></head>
<body><h1>OpenMuse EEG / AUX dashboard</h1>
<div class="panel"><input id="address" placeholder="Muse Bluetooth address" size="25"><button id="findButton" onclick="findMuse()">Find</button><button id="connectButton" onclick="connectMuse()">Connect</button><button id="startButton" onclick="startCapture()">Start</button><button id="stopButton" onclick="stopCapture()">Stop</button><span id="status">disconnected</span><p id="message" class="muted"></p></div>
<div class="panel"><b>EEG / AUX channels</b><div id="eegChecks"></div><div id="eegValues" class="muted">No samples received</div><canvas id="eegPlot"></canvas></div>
<div class="panel"><b>Accelerometer / gyroscope channels</b><div id="imuChecks"></div><div id="imuValues" class="muted">No samples received</div><canvas id="imuPlot"></canvas></div>
<p class="muted">Decoded CSV files are written to the server output directory while Capture is running.</p>
<script>
const EEG=["EEG_TP9","EEG_AF7","EEG_AF8","EEG_TP10","AUX_1","AUX_2","AUX_3","AUX_4"], IMU=["ACC_X","ACC_Y","ACC_Z","GYRO_X","GYRO_Y","GYRO_Z"];
function checks(id,names){document.getElementById(id).innerHTML=names.map((n,i)=>`<label><input type=checkbox id="${id}${i}" checked onchange="draw()">${n}</label>`).join('')};checks('eeg',EEG);checks('imu',IMU);
async function api(path,body){let r=await fetch(path,{method:body?'POST':'GET',headers:{'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});return r.json()}
function setMessage(text){document.getElementById('message').textContent=text}
async function findMuse(){setMessage('Searching for Muse devices...');try{let x=await api('/api/find',{});if(x.devices?.length)document.getElementById('address').value=x.devices[0].address;setMessage(x.message||JSON.stringify(x.devices))}catch(e){setMessage('Discovery failed: '+e)}}
async function connectMuse(){setMessage('Connecting...');try{let x=await api('/api/connect',{address:document.getElementById('address').value});setMessage(x.message||'')}catch(e){setMessage('Connection request failed: '+e)}}
async function startCapture(){setMessage('Starting capture...');try{let x=await api('/api/start',{});setMessage(x.message||'')}catch(e){setMessage('Start failed: '+e)}}
async function stopCapture(){setMessage('Stopping capture...');try{let x=await api('/api/stop',{});setMessage(x.message||'')}catch(e){setMessage('Stop failed: '+e)}}
function plot(id,data,names,group){let c=document.getElementById(id),ctx=c.getContext('2d'),w=c.width=c.clientWidth*devicePixelRatio,h=c.height=c.clientHeight*devicePixelRatio;ctx.clearRect(0,0,w,h);if(!data.length)return;let active=names.map((_,i)=>document.getElementById(group+i).checked),t=data.map(x=>x[0]),t0=t[t.length-1],xs=t.map(x=>(x-t0)*w/5),vals=names.map((_,i)=>data.map(x=>x[i+1]));let lo=Infinity,hi=-Infinity;vals.forEach((v,i)=>{if(active[i])v.forEach(x=>{lo=Math.min(lo,x);hi=Math.max(hi,x)})});if(!isFinite(lo))return;if(hi==lo){hi++;lo--}ctx.font='12px system-ui';names.forEach((n,i)=>{if(!active[i])return;ctx.beginPath();vals[i].forEach((v,k)=>{let y=h-(v-lo)/(hi-lo)*h; k?ctx.lineTo(xs[k]+w,y):ctx.moveTo(xs[k]+w,y)});ctx.strokeStyle=`hsl(${i*360/names.length},80%,65%)`;ctx.stroke();ctx.fillStyle=ctx.strokeStyle;ctx.fillText(n,8,16+i*15)});}
let latest={eeg:[],imu:[]};function draw(){plot('eegPlot',latest.eeg,EEG,'eeg');plot('imuPlot',latest.imu,IMU,'imu')}
function values(id,names,rows){if(!rows.length){document.getElementById(id).textContent='No samples received';return}let row=rows[rows.length-1];document.getElementById(id).textContent=names.map((n,i)=>`${n}: ${Number(row[i+1]).toFixed(3)}`).join('  |  ')}
async function poll(){try{let x=await api('/api/data');latest=x;document.getElementById('status').textContent=x.status+(x.recording?' / capturing':'');document.getElementById('startButton').disabled=x.status!=='connected'||x.recording;document.getElementById('stopButton').disabled=!x.recording;if(x.message)setMessage(x.message);values('eegValues',EEG,x.eeg);values('imuValues',IMU,x.imu);draw()}catch(e){setMessage('Dashboard update failed: '+e)}}setInterval(poll,200);window.onresize=draw;poll();
</script></body></html>"""


def make_handler(state: AppState):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send_json(self, value: dict, code: int = 200):
            payload = json.dumps(value).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def body(self):
            size = int(self.headers.get("Content-Length", 0))
            return json.loads(self.rfile.read(size) or b"{}")

        def do_GET(self):
            path = urlparse(self.path).path
            if path == "/":
                payload = HTML.encode()
                self.send_response(200); self.send_header("Content-Type", "text/html"); self.send_header("Content-Length", str(len(payload))); self.end_headers(); self.wfile.write(payload)
            elif path == "/api/data":
                with state.lock:
                    self.send_json({"status": state.status, "recording": state.recording, "message": state.message, "eeg": list(state.eeg), "imu": list(state.imu)})
            else:
                self.send_json({"error": "not found"}, 404)

        def do_POST(self):
            path, data = urlparse(self.path).path, self.body()
            if path == "/api/find":
                try:
                    import OpenMuse
                    devices = OpenMuse.find_muse(timeout=10, verbose=False)
                    self.send_json({"devices": devices, "message": "Select a device and press Connect"})
                except Exception as exc:
                    self.send_json({"devices": [], "message": f"Discovery failed: {exc}"}, 500)
            elif path == "/api/connect":
                address = str(data.get("address", "")).strip()
                if not address:
                    self.send_json({"message": "Choose a Muse device or enter its address"}, 400)
                    return
                with state.lock:
                    if state.status in ("connecting", "connected"):
                        self.send_json({"message": "Already connected"}); return
                    state.address, state.status = address, "connecting"
                    state.stop_event.clear()
                    state.stream_thread = threading.Thread(target=run_stream, args=(state,), daemon=True); state.stream_thread.start()
                self.send_json({"message": "Connecting..."})
            elif path == "/api/start":
                with state.lock:
                    if state.status != "connected": self.send_json({"message": "Connect to a Muse first"}, 409); return
                    if state.recording: self.send_json({"message": "Capture is already running"}); return
                    state.eeg.clear(); state.imu.clear()
                    state.start_files(); state.recording = True; state.message = "Capturing decoded data"
                self.send_json({"message": "Capture started"})
            elif path == "/api/stop":
                with state.lock:
                    state.recording = False; state.stop_files(); state.message = "Capture stopped"
                self.send_json({"message": "Capture stopped"})
            else:
                self.send_json({"error": "not found"}, 404)
    return Handler


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the OpenMuse browser dashboard")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--output-dir", type=Path, default=Path("data/raw/openmuse"))
    args = parser.parse_args()
    state = AppState(args.output_dir)
    server = ThreadingHTTPServer((args.host, args.port), make_handler(state))
    print(f"OpenMuse dashboard: http://{args.host}:{args.port}/")
    print(f"Decoded CSV output: {args.output_dir}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        with state.lock:
            state.status = "disconnected"; state.stop_files()
        server.server_close()


if __name__ == "__main__":
    main()
