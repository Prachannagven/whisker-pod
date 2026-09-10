# Whisker Pod — Hardware Specification & Design Requirements

**Project**: Wireless trigger/sensor pod for Muse S Athena EEG headbands (10-device fleet)
**Document purpose**: Circuit and PCB design handoff
**Status**: Architecture finalized; several component selections remain open (flagged below)

---

## 1. Project overview

The Whisker pod is a compact, battery-powered add-on board that:

1. Delivers a precisely-scaled trigger/marker signal into one of the Muse S Athena's auxiliary EEG channels (via USB-C AUX pins), synchronized across a fleet of 10 units using a shared IR remote.
2. Wires three external EEG-style electrodes directly into three of the Muse's other AUX channels, with no active electronics in that path.
3. Independently senses ambient VOC, light, and sound level, and logs them to onboard flash with timestamps — **not** multiplexed into the EEG stream.
4. Supports configuration, firmware updates, and sensor-log retrieval over USB via a companion web app.
5. Runs on a rechargeable LiPo cell with aggressive low-power-mode usage between events.

The design intentionally keeps the Muse-facing signal path (electrodes + trigger) completely separate from the sensing/logging path, so environmental data is unconstrained by the EEG amplifier's bandwidth and filtering.

---

## 2. System block architecture

![Whisker pod block diagram](whisker_pod_block_diagram.png)

Dashed lines indicate: the alternate SPI path to flash when the MCP2210 has bus ownership (USB docked), the charge IC's STAT read into the MCU, and the shared SWDIO/SWCLK connection into the electrode header (active only during programming/debug — see §3.8).

---

## 3. Subsystem requirements

### 3.1 Power

| Item | Requirement |
|---|---|
| Battery | Single-cell LiPo, 3.0–4.2V nominal range |
| Charge management | Linear Li-ion/LiPo charger IC (e.g. MCP73831-class), USB-powered, standard safety timeout/thermal regulation per datasheet |
| System rail | **Finalized: 3.3V throughout** (MCU, sensors, flash, IR receiver, MCP2210). *Rationale: a lower rail (~2.5V) was considered for power savings but rejected — dynamic power savings only apply during brief active windows, sleep current dominates total battery life and doesn't scale meaningfully with voltage in this range, and 3.3V avoids logic-level mismatches with the MCP2210 while widening flash-part selection. On a LiPo-scale energy budget this tradeoff isn't worth the added complexity.* |
| Voltage conversion | Buck/LDO regulator stepping LiPo → 3.3V. Needs an always-on output for the MCU and a separate switchable output for peripherals (sensors, IR receiver), gated by MCU GPIO |
| Suggested parts | Always-on buck: TI TPS62740-series (or equivalent nanoPower buck). |
| Peripheral rail switch | **Finalized: discrete logic-level P-channel MOSFET**, not a dedicated load-switch IC. Source tied to the 3.3V rail, drain feeds the switched peripheral rail, gate driven by an MCU GPIO with a pull-up resistor to source (ensures rail defaults OFF before the GPIO is configured at boot). Candidate parts: AO3401A, DMG2305UX, Si2305 — chosen for low enough Vgs(th) to fully enhance with a 3.3V gate swing. |
| Peripheral rail design notes | (1) **Inrush**: acceptable without extra taming for this load (VOC/light sensors, mic, IR receiver — small bulk capacitance); if larger decoupling caps are added later, consider a series gate resistor to slow turn-on. (2) **Reverse-current path**: check the FET's body diode does not create a leakage path back onto the switched rail — this interacts directly with the I2C pull-up reference requirement in §3.4. |
| Battery voltage sense | **Finalized: gated.** Resistive divider from LiPo+ to an MCU ADC pin, switched in-line by a high-side P-FET controlled by a spare GPIO. The divider must draw **zero continuous current** — firmware enables the FET only for the brief moment it samples the ADC, then disables it immediately. Target ratio: attenuate 4.2V max to ≤3.0V at the ADC input (e.g. 100kΩ / 240kΩ, ~0.706 ratio) |
| Low-power requirement | MCU in Stop mode by default; peripheral rail off by default; battery-sense FET off by default; wake only on IR event or scheduled sensor poll |

### 3.2 MCU

| Item | Requirement |
|---|---|
| Part | STM32L031K6U6TR (UFQFPN-32) — confirm final pin-count is sufficient once full peripheral list is routed (§6) |
| Wake sources | EXTI from IR receiver output pin; RTC/timer wake for periodic sensor polling |
| Peripherals used | I2C (sensors + expansion header), DAC (trigger output), SPI (flash, arbitrated with MCP2210), EXTI (IR), ADC (battery sense), GPIO (rail enables, arbitration sense) |
| SWD | SWDIO/SWCLK (PA13/PA14) are physically routed onto the shared electrode header for connector compactness — **not** electrically isolated from the electrode path. See §3.8 for the isolation requirement this imposes on firmware and hardware. |

### 3.3 IR receiver

| Item | Requirement |
|---|---|
| Part | **Finalized: TSOP38238 / TSOP39238** (38kHz IR receiver, through-hole/SMD variants respectively), confirmed compatible with 3.3V rail |
| Interface | Digital output pin to MCU GPIO configured as EXTI, edge-triggered wake from Stop mode |
| Decode | NEC (or applicable) protocol decode via MCU timer capture, in firmware — no dedicated IrDA peripheral use |

### 3.4 Environmental sensing

| Sensor | Interface | Notes |
|---|---|---|
| VOC | I2C | Part TBD (SGP40 vs BME688 — open decision, see §5) |
| Ambient light | I2C | Part TBD (VEML6030-class candidate) |
| Ambient sound level | I2S mic (RMS/level computed in firmware — **not** raw audio streaming) | Native I2S-PCM mic preferred to avoid PDM-to-PCM conversion overhead |
| I2C expansion header | Physical header exposing SDA/SCL/3V3/GND for future sensor additions | Must not be on the same rail domain as anything time-critical; pull-ups sized for the full expected bus load |

**Requirement**: all I2C bus pull-up resistors (VOC/light sensors and the expansion header) must be referenced to the **switched peripheral rail**, not the always-on MCU rail. If pulled up to the always-on rail instead, the bus would weakly power the sensors through their I2C pins even while the peripheral rail's P-FET is switched off (via the FET's body diode or the sensor's internal ESD structure), defeating the deep-sleep power-down.

**Requirement**: none of these sensor values are injected into the Muse AUX stream. They are timestamped and written to the onboard flash log only.

### 3.5 Storage

| Item | Requirement |
|---|---|
| Part | SPI NOR flash, **3.3V rail confirmed**. Candidates: standard 2.7–3.6V-range parts (e.g. Macronix MX25 / ISSI IS25LP series) rather than low-voltage-only parts like the GD25LQ series — final part number still open, see §5 |
| Capacity | Minimum sized to support several hours of continuous sensor logging at the target sample rate (design-time calculation required — see §7) |
| Contents | Sensor log (timestamped VOC/light/sound), device configuration block, firmware image (for software-bootloader updates) |

### 3.6 USB–SPI bridge & bus arbitration

| Item | Requirement |
|---|---|
| Part | MCP2210 (or equivalent USB-to-SPI bridge) |
| Function | When docked via USB: exposes the onboard flash to the host web app for configuration read/write, sensor-log retrieval, and firmware image upload |
| Bus arbitration | **VBUS-presence-gated.** MCU's NRST is tied to a VBUS-sense signal (level-shifted/divided from USB 5V) such that: USB connected → MCU held in reset (SPI pins high-Z, MCP2210 has exclusive bus access); USB disconnected → MCU released from reset, resumes normal SPI ownership. No explicit software handshake needed. |
| Logic levels | MCP2210 SPI I/O is fixed at 3.3V logic — this is the reason the whole system is being kept on a single 3.3V rail rather than mixed voltage domains |

### 3.7 Trigger / Muse interface

| Item | Requirement |
|---|---|
| Signal source | STM32 internal DAC, firmware-driven |
| Frequency constraints | Encoded signal must stay within **5–100 Hz** (Muse AC-coupling high-pass ~0.5–1Hz on the low end; 256 Hz sample rate → 128 Hz Nyquist limit on the high end) |
| Attenuation | Two-stage resistive divider, ~1:47.7 per stage, scaling 3.3V logic down to the Muse AUX safe input range (~1.45mV peak) |
| Buffering | Interstage buffer between the two divider stages is **optional** — may be omitted if the second stage's input resistor is pre-compensated for the ~2% loading error introduced by omitting it. Final-stage-to-Muse buffering is **not required** — Thevenin resistance at that node (~1kΩ) is low enough that direct connection is acceptable (verified: negligible thermal noise, no meaningful ADC loading) |
| Target pin | Muse USB-C AUX pin **10** (pins 2, 3, 8 reserved for direct electrodes) |

### 3.8 Electrode interface

| Item | Requirement |
|---|---|
| Connection | 3 external electrode leads wire **directly** to Muse USB-C AUX pins 2, 3, 8 — no active analog electronics (op-amps, dividers, switches) in this signal path |
| Header pin sharing | The physical electrode header shares two of its pins with the MCU's SWDIO (PA13) and SWCLK (PA14) debug lines, so a separate SWD connector isn't needed. This means the MCU **is** electrically present on the electrode path via these two pins — it is not a fully passive path — even though electrode signals never route through internal MCU circuitry such as the ADC. |
| SWD isolation requirement | Firmware **must** reconfigure PA13/PA14 out of their power-on-reset debug alternate-function mode and into high-impedance analog-input mode (internal pull-up/pull-down disabled) immediately during startup, before any electrode recording begins — so the MCU presents no meaningful load on those two electrode lines during normal operation. On a power-on-reset (e.g. to reprogram the device), PA13/PA14 default back to SWD function automatically per the STM32 boot ROM, so a debugger can reconnect without any hardware change or jumper. |
| Operational constraint | Because two of the three electrode lines double as the debug port, an SWD probe connection and a live electrode/Muse recording are **mutually exclusive** — treat firmware development/programming and live data collection as separate operating modes, not concurrent ones. This should be called out in the board's user documentation, not just the firmware. |
| Protection | ESD protection diodes on each electrode line (working voltage ~3.6V class), since these leads are exposed to external contact |
| Ground | Electrode reference/shield ties to the shared system ground (see §3.9) |

### 3.9 Grounding

| Item | Requirement |
|---|---|
| Reference | Single common ground plane referenced to the Muse GND shell (USB-C pins A1/A12) |
| Noise isolation | Buck/LDO switching-noise return path must be routed to minimize loop area between its output capacitors and the regulator ground — kept physically separate from the sensitive analog (electrode/trigger) ground return where board layout allows |
| SWD | Programmer and board share the same GND reference during flashing |

### 3.10 Status LED

| Item | Requirement |
|---|---|
| Function | Visual indication of device state to the user without needing the web app — e.g. charging, charge complete, powered-on/active, low battery, or fault |
| Driver | **Finalized: MCU GPIO-driven** (single-color LED, or multi-color if distinct states are wanted). Not tied to the charge IC's status pin — the MCU is responsible for reading charge status (and any other state) and driving the LED itself, so all indicated states (charging, charge complete, active, low battery, fault) go through firmware logic |
| Charge-status input | MCU reads the charge IC's STAT output (e.g. MCP73831's open-drain STAT pin, pulled up to 3.3V) on a GPIO input, to determine charging vs. charge-complete state for the LED logic |
| Power discipline | LED must be **off by default in deep sleep** — only illuminated during active states (charging, USB-connected, brief wake/activity blink) so it does not undermine the low-power budget. Firmware controls duty cycle/blink pattern rather than driving it continuously |
| Placement | Visible from outside the enclosure without requiring disassembly |

### 3.11 USB-C connector wiring

| Item | Requirement |
|---|---|
| VBUS / GND | All VBUS pins (A4, A9, B4, B9) tied together; all GND pins (A1, A12, B1, B12) tied together |
| CC pins | CC1 (A5) and CC2 (B5) **not** tied together — each gets its own 5.1kΩ pull-down to ground (device/UFP configuration) |
| AUX pins | Pins 2, 3, 8, 10 (single-row numbering) routed per the alphanumeric mapping in the reference notes (A2/B11, A3/B10, A8/B8, A10/B3) — bridge mirror pairs for cable-orientation independence |

---

## 4. Firmware / boot architecture (for context — not this document's deliverable, but constrains hardware)

- STM32's ROM bootloader supports reprogramming over several interfaces but **cannot execute code directly from external SPI flash** (no XIP on this MCU family).
- Firmware update path: a small resident bootloader in internal flash reads a new firmware image from the external SPI NOR (written there by the web app via MCP2210) and copies it into internal flash before jumping to it.
- This has no PCB-level implication beyond ensuring the SPI flash is reliably accessible to both the MCU and the MCP2210 per the arbitration scheme in §3.6.

---

## 5. Open decisions (deliberately left for design phase / undergrad judgment)

| Decision | Status | Notes |
|---|---|---|
| VOC sensor part | Open | SGP40 vs BME688 — tradeoff between BME688's broader 4-in-1 sensing and SGP40's reportedly better per-compound VOC response. Choose based on final feature requirements. |
| Ambient light sensor part | Open | VEML6030-class is the leading candidate; confirm against final board footprint. |
| SPI NOR flash part number | Open | Voltage compatibility is resolved (3.3V rail) — select a specific part from standard 2.7–3.6V-range options (e.g. Macronix MX25 / ISSI IS25LP series) sized per §7. |
| Buck converter exact part number | Suggested, not locked | TPS62740-series suggested as a nanoPower always-on buck; confirm against final current budget once sensor selection is finalized. |
| Peripheral-rail P-FET exact part | Suggested, not locked | AO3401A / DMG2305UX / Si2305 candidates — confirm Vgs(th) and body-diode leakage against final peripheral rail current draw. |
| Charge IC exact part | Suggested, not locked | MCP73831-class assumed; confirm charge current matches chosen LiPo cell capacity. |
| Fuel gauge / state-of-charge reporting | Open | Not yet decided whether the web app needs live battery percentage (would require a coulomb-counter IC, e.g. MAX17048) or whether the simple gated voltage-divider ADC read is sufficient. |

---

## 6. Pin budget checklist (to verify before finalizing MCU package)

Confirm the following STM32L031K6U6TR peripherals can be routed without alternate-function conflicts:

- [ ] I2C1 (VOC + light sensors + expansion header, shared bus)
- [ ] I2S or SPI2 (microphone)
- [ ] SPI1 (NOR flash, arbitrated with MCP2210)
- [ ] DAC output (trigger channel)
- [ ] ADC input (battery voltage sense)
- [ ] EXTI-capable GPIO (IR receiver wake)
- [ ] GPIO × 2–3 (peripheral rail enable, battery-sense FET gate, any arbitration-sense input)
- [ ] GPIO × 1 (status LED driver, MCU-driven — finalized)
- [ ] GPIO × 1 input (charge IC STAT pin read, for LED logic)
- [ ] SWDIO/SWCLK (PA13/PA14) — confirmed shared with the electrode header; verify firmware can reconfigure these to analog-input/Hi-Z mode at startup without affecting debug reconnect on next reset

If this does not fit comfortably on the 32-pin package, escalate to a higher pin-count STM32L0 variant (e.g. 48-pin LQFP) before finalizing the schematic.

---

## 7. Design-phase calculations required

The undergrad designer should produce and document:

1. **Divider resistor values** for the two-stage trigger attenuator (target ~1:47.7 per stage, final output ≤1.45mV from a 3.3V logic swing), with loading-error compensation if the interstage buffer is omitted.
2. **Battery-sense divider values**, confirming ADC input stays within safe range across the full 3.0–4.2V LiPo range.
3. **Flash capacity sizing** against the target sensor sample rate and desired continuous logging duration.
4. **Current budget** across active and sleep states to size the buck converter and estimate battery life between charges.
5. **ESD diode selection** for the electrode lines, rated appropriately for the 3.3V system.
6. **Peripheral-rail P-FET gate drive**: confirm chosen part's Vgs(th) fully enhances at 3.3V, size the gate pull-up resistor, and verify (via datasheet or bench test) that body-diode leakage back onto the switched rail is negligible given the I2C pull-up reference requirement in §3.4.

---

## 8. Deliverables expected from this design phase

1. Full schematic (power, MCU, sensors, flash, USB bridge, Muse interface, electrode interface)
2. PCB layout with the following explicit layout requirements:
   - Single shared ground plane referenced to Muse GND shell
   - Physical separation of switching (buck) return path from analog/trigger signal return path where achievable
   - ESD protection placed immediately at the electrode connector entry point, covering the SWD-shared lines as well as the third electrode line
   - SWD lines (PA13/PA14) routed to the electrode header per §3.8 — **not** a separate connector; confirm firmware disables debug alternate-function mode at boot
3. Bill of materials with all part numbers finalized (including resolution of §5 open items)
4. Basic bring-up test plan (power rail verification, MCU programming via SWD, verification that PA13/PA14 correctly enter Hi-Z after firmware boot and do not load the electrode lines, sensor I2C bus scan, trigger output waveform check on the DAC pin before connecting to a live Muse unit)

---

*This document reflects architecture decisions made through iterative design review. Any deviation from the requirements above (particularly rail voltage, grounding scheme, or the Muse AUX pin assignment) should be flagged back before proceeding to layout.*
