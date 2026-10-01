#!/usr/bin/env python3
"""Stream Muse S Athena EEG (including AUX1--AUX4) and IMU data over LSL.

Install OpenMuse first::

    python -m pip install https://github.com/DominiqueMakowski/OpenMuse/zipball/main

Find a device with ``--find``, then pass its Bluetooth address with ``--address``.
OpenMuse publishes two LSL streams for this script:

* ``Muse-EEG (<address>)``: EEG_TP9, EEG_AF7, EEG_AF8, EEG_TP10,
  AUX_1, AUX_2, AUX_3, AUX_4
* ``Muse-ACCGYRO (<address>)``: ACC_X/Y/Z and GYRO_X/Y/Z

The default ``p1041`` preset is intentional: it enables the eight-channel EEG
stream on Muse S Athena.  A consumer such as LabRecorder, MNE-LSL, or the
OpenMuse viewer can subscribe to the published streams while this process runs.
"""

from __future__ import annotations

import argparse
import csv
import threading
import time
from collections import deque
from datetime import datetime, timezone
import sys
from pathlib import Path


EEG_CHANNELS = (
    "EEG_TP9",
    "EEG_AF7",
    "EEG_AF8",
    "EEG_TP10",
    "AUX_1",
    "AUX_2",
    "AUX_3",
    "AUX_4",
)
IMU_CHANNELS = ("ACC_X", "ACC_Y", "ACC_Z", "GYRO_X", "GYRO_Y", "GYRO_Z")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Stream Muse Athena EEG/AUX and accelerometer/gyro data over LSL."
    )
    parser.add_argument(
        "--address",
        help="Muse Bluetooth address (required unless --find is used).",
    )
    parser.add_argument(
        "--find",
        action="store_true",
        help="Scan for nearby Muse devices and exit.",
    )
    parser.add_argument(
        "--duration",
        type=float,
        default=None,
        help="Stop after this many seconds; run until Ctrl+C when omitted.",
    )
    parser.add_argument(
        "--preset",
        default="p1041",
        help="Muse preset. p1041 enables EEG8 (four EEG + four AUX) and IMU.",
    )
    parser.add_argument(
        "--record-raw",
        metavar="PATH",
        type=Path,
        help="Also save the raw BLE packets to PATH.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw/openmuse"),
        help="Directory for decoded EEG and ACC/GYRO CSV files (default: %(default)s).",
    )
    parser.add_argument(
        "--no-plot",
        action="store_true",
        help="Publish and save data without opening the live plot.",
    )
    parser.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress OpenMuse progress messages.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    # Keep imports here so --help works even before OpenMuse is installed.
    try:
        import OpenMuse
    except ImportError as exc:
        print(
            "OpenMuse is not installed. Install it with:\n"
            "  python -m pip install "
            "https://github.com/DominiqueMakowski/OpenMuse/zipball/main",
            file=sys.stderr,
        )
        return 2

    if args.find:
        OpenMuse.find_muse(verbose=True)
        return 0

    if not args.address:
        print("error: --address is required (or use --find first)", file=sys.stderr)
        return 2
    if args.duration is not None and args.duration <= 0:
        print("error: --duration must be positive", file=sys.stderr)
        return 2

    print("Requested EEG channels:", ", ".join(EEG_CHANNELS))
    print("Requested IMU channels:", ", ".join(IMU_CHANNELS))
    print("LSL consumers can subscribe to Muse-EEG and Muse-ACCGYRO.")

    # OpenMuse's EEG8 decoder labels the last four channels as the amplified
    # AUX inputs.  Restricting sensors here avoids starting optics/battery
    # outlets while retaining both EEG/AUX and six-axis ACC/GYRO data.
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    eeg_path = args.output_dir / f"muse_eeg_{stamp}.csv"
    imu_path = args.output_dir / f"muse_accgyro_{stamp}.csv"

    # OpenMuse publishes decoded data over LSL. This thread keeps that publisher
    # running while the main thread consumes the same streams for CSV and plotting.
    stream_thread = threading.Thread(
        target=OpenMuse.stream,
        kwargs={
            "address": args.address,
            "preset": args.preset,
            "duration": args.duration,
            "record": str(args.record_raw) if args.record_raw else False,
            "verbose": not args.quiet,
            "sensors": ["EEG", "ACCGYRO"],
        },
        daemon=True,
    )
    stream_thread.start()

    try:
        from mne_lsl.lsl import StreamInlet, resolve_streams
    except ImportError:
        print("mne-lsl is required for live display and decoded capture.", file=sys.stderr)
        return 2

    # Give the BLE publisher time to connect and announce its LSL outlets.
    eeg_info = imu_info = None
    deadline = time.monotonic() + 20.0
    while time.monotonic() < deadline and (eeg_info is None or imu_info is None):
        if eeg_info is None:
            found = resolve_streams(timeout=0.5, stype="EEG", minimum=1)
            eeg_info = next((s for s in found if args.address.lower().replace(":", "") in s.source_id.lower().replace(":", "")), None)
            if eeg_info is None and len(found) == 1:
                eeg_info = found[0]
        if imu_info is None:
            found = resolve_streams(timeout=0.5, stype="ACCGYRO", minimum=1)
            imu_info = next((s for s in found if args.address.lower().replace(":", "") in s.source_id.lower().replace(":", "")), None)
            if imu_info is None and len(found) == 1:
                imu_info = found[0]

    if eeg_info is None or imu_info is None:
        print("Timed out waiting for OpenMuse EEG/ACCGYRO LSL streams.", file=sys.stderr)
        return 1

    eeg_inlet = StreamInlet(eeg_info)
    imu_inlet = StreamInlet(imu_info)
    eeg_inlet.open_stream()
    imu_inlet.open_stream()
    print(f"Saving decoded EEG/AUX data to {eeg_path}")
    print(f"Saving decoded ACC/GYRO data to {imu_path}")

    eeg_file = eeg_path.open("w", newline="", encoding="utf-8")
    imu_file = imu_path.open("w", newline="", encoding="utf-8")
    eeg_writer = csv.writer(eeg_file)
    imu_writer = csv.writer(imu_file)
    eeg_writer.writerow(["lsl_time", *EEG_CHANNELS])
    imu_writer.writerow(["lsl_time", *IMU_CHANNELS])

    # Import plotting only after the stream is confirmed, so --no-plot remains
    # usable on a headless acquisition computer.
    import numpy as np

    eeg_history = [deque(maxlen=256 * 5) for _ in EEG_CHANNELS]
    imu_history = [deque(maxlen=52 * 5) for _ in IMU_CHANNELS]
    eeg_times = deque(maxlen=256 * 5)
    imu_times = deque(maxlen=52 * 5)

    def read_available():
        eeg_samples, eeg_ts = eeg_inlet.pull_chunk(timeout=0.0, max_samples=1024)
        if len(eeg_ts):
            arr = np.asarray(eeg_samples, dtype=float)
            for row, ts in zip(arr, eeg_ts):
                eeg_writer.writerow([float(ts), *row.tolist()])
                eeg_times.append(float(ts))
                for k, value in enumerate(row):
                    eeg_history[k].append(float(value))
        imu_samples, imu_ts = imu_inlet.pull_chunk(timeout=0.0, max_samples=512)
        if len(imu_ts):
            arr = np.asarray(imu_samples, dtype=float)
            for row, ts in zip(arr, imu_ts):
                imu_writer.writerow([float(ts), *row.tolist()])
                imu_times.append(float(ts))
                for k, value in enumerate(row):
                    imu_history[k].append(float(value))
        eeg_file.flush()
        imu_file.flush()

    try:
        if args.no_plot:
            while stream_thread.is_alive():
                read_available()
                time.sleep(0.05)
        else:
            import matplotlib.pyplot as plt
            from matplotlib.animation import FuncAnimation

            fig, (eeg_ax, gyro_ax) = plt.subplots(2, 1, sharex=False, figsize=(13, 8))
            eeg_lines = [eeg_ax.plot([], [], label=name)[0] for name in EEG_CHANNELS]
            gyro_lines = [gyro_ax.plot([], [], label=name)[0] for name in IMU_CHANNELS]
            eeg_ax.set_title("Muse EEG and AUX channels")
            eeg_ax.set_ylabel("Amplitude")
            eeg_ax.legend(ncol=4, fontsize="small", loc="upper right")
            gyro_ax.set_title("Muse accelerometer and gyroscope")
            gyro_ax.set_xlabel("Seconds")
            gyro_ax.set_ylabel("Device units")
            gyro_ax.legend(ncol=3, fontsize="small", loc="upper right")

            def update(_frame):
                read_available()
                if eeg_times:
                    x = np.asarray(eeg_times) - eeg_times[-1]
                    for line, values in zip(eeg_lines, eeg_history):
                        line.set_data(x, values)
                    eeg_ax.set_xlim(-5, 0)
                    eeg_ax.relim()
                    eeg_ax.autoscale_view(scalex=False, scaley=True)
                if imu_times:
                    x = np.asarray(imu_times) - imu_times[-1]
                    for line, values in zip(gyro_lines, imu_history):
                        line.set_data(x, values)
                    gyro_ax.set_xlim(-5, 0)
                    gyro_ax.relim()
                    gyro_ax.autoscale_view(scalex=False, scaley=True)
                return [*eeg_lines, *gyro_lines]

            animation = FuncAnimation(
                fig, update, interval=50, blit=False, cache_frame_data=False
            )
            plt.tight_layout()
            plt.show()
    except KeyboardInterrupt:
        pass
    finally:
        eeg_file.close()
        imu_file.close()
        eeg_inlet.close_stream()
        imu_inlet.close_stream()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
