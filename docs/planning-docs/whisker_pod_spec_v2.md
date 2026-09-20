# Whisker Pod v2 — hardware and firmware design specification

**Revision:** 2.5, 2026-09-20 — TSOP38238 selected for increased IR sensitivity

**Purpose:** Design handoff for a compact Muse S Athena synchronization and environmental-recording accessory.

**Status:** Requirements and proposed architecture; not a fabrication release. Procurement, Athena electrical characterization, optical coverage, and end-to-end timing gates remain open (§13).

**Predecessor:** [whisker_pod_spec_v1.md](whisker_pod_spec_v1.md). This document supersedes its architecture, not the existing schematic or PCB files.

## 1. Component list

| Component | Model Number | Spec | LCSC Number |
|---|---|---|---|
| Microcontroller | STM32L452CEU6 | Cortex-M4F, 80 MHz, 512 KiB flash, 160 KiB SRAM, SAI/I²S, USB FS, DAC, SPI, UFQFPN48; no TrustZone; qty 1 | [C222355](https://www.lcsc.com/product-detail/C222355.html) |
| SPI NAND flash | W25N04KVZEIR | 4 Gbit / 512 MiB, 3.3 V, standard/dual/quad SPI, on-die ECC, WSON8; qty 2 | [C5342170](https://www.lcsc.com/product-detail/C5342170.html) |
| IR receiver | TSOP38238 | Integrated 38 kHz receiver with legacy AGC2, approximately 950 nm peak sensitivity, active-low output, 2.0–5.5 V; qty 1 | [C141632](https://www.lcsc.com/product-detail/C141632.html) |
| Digital microphone | ICS-43434 | I²S output, 24-bit source converted to stored 16-bit PCM, supports 32 kHz operation; qty 1; discontinued but acceptable for prototype fleet | [C5656610](https://www.lcsc.com/product-detail/C5656610.html) |
| Gas/environment sensor | BME688 | I²C, gas resistance plus temperature, humidity and pressure; 1 Hz configured measurement; qty 1 | [C3664478](https://www.lcsc.com/product-detail/C3664478.html) |
| Ambient-light sensor | VEML6030 | I²C, 16-bit ambient-light measurement; 1 Hz reading; qty 1 | [C132182](https://www.lcsc.com/product-detail/C132182.html) |
| System LDO | TLV75533PDBVR | Fixed 3.3 V, 500 mA, SOT-23-5; single system regulator; qty 1 | [C404027](https://www.lcsc.com/product-detail/C404027.html) |
| LiPo charger and power-path controller | MCP73871T-2CCI/ML | Single-cell 4.2 V charging, USB/battery load sharing and source arbitration, QFN20; qty 1 | [C511310](https://www.lcsc.com/product-detail/C511310.html) |
| Protected LiPo cell | TBD | Approximately 1300 mAh planning value; exact cell, protection and NTC require runtime and mechanical qualification | TBD |
| Muse mating connector | TBD | Must expose and preserve the verified Athena AUX contacts; keyed orientation until reversible wiring is proven | TBD |
| Host USB connector and protection | TBD | USB 2.0 FS device connection, charging input, CC resistors where required, and low-capacitance ESD protection | TBD |
| HSE and LSE crystals | TBD | Frequencies, load capacitance and stability selected from the final STM32 clock tree and timing budget | TBD |
| Electrode protection network | TBD | Three matched passive channels; leakage, capacitance, resistance and fault limits require Athena characterization | TBD |
| Marker attenuator passives | TBD | Two 100 kΩ / 1 kΩ stages, 0.1% low-tempco resistors, subject to measured AUX impedance | TBD |
| Remaining passives and indicators | TBD | Decoupling, pull-ups, USB/NAND terminations, IR supply filter, battery sensing and status LED; values finalized in the schematic | TBD |

This is the authoritative design-level component list. `TBD` means the function is required but no exact LCSC-orderable part has been qualified; it must not be omitted or purchased from another distributor. The released schematic BOM must expand the grouped rows into individual manufacturer part numbers, values, packages, quantities and LCSC numbers. Section 12 retains procurement evidence, alternatives and supply limitations.

## 2. Agreed requirements and boundaries

| Requirement | v2 requirement |
|---|---|
| Procurement | **All purchased components must come through LCSC**, including battery, connectors, protection, clocks, and passives. A manufacturer datasheet hosted elsewhere is a technical reference, not authorization to buy elsewhere. |
| Mechanics | PCB outline **strictly less than 60 × 10 mm**. Use **59 × 9 mm** as the layout target. Battery may be mounted separately on the headset strap. Total assembly thickness and weight are not yet constrained. |
| Runtime | **16 hours** of scheduled recording on one charge, with audio, environmental sensing, and IR reception operating together. |
| Audio | **Mono, 32,000 samples/s, signed 16-bit PCM; capture 100 ms every 500 ms.** Each clip contains 3,200 samples (6,400 bytes), with a scheduled 400 ms gap; 20% coverage. No compression, alternate audio rates, or 24-bit stored audio in the baseline. |
| Environment | One fresh ambient-light measurement and one fresh gas-sensor measurement per second. Gas sensor selection restricted to **BME688 or SGP40**. |
| Storage | **At least 1 GB of allocatable nonvolatile log space** after device-management reserves; reserve at least 0.85 GB free before a 16-hour session. Use two 4-Gbit SPI NAND devices. External memory communication is restricted to SPI/QSPI/I2C; **no eMMC or SDMMC storage interface**. |
| MCU | **STM32L452CEU6, Cortex-M4 without TrustZone**, with DSP/FPU, DMA, SPI, I2S via SAI, native USB, DAC and timer capture. 160 KiB SRAM; verify the revised allocation in §8. Microphone I2S and host USB remain unchanged. |
| EEG connections | Three passive external electrode inputs into Athena AUX channels; the fourth AUX channel carries a synchronization marker. Muse acquires EEG; the pod does not digitize EEG. |
| Synchronization | **500 µs target and 1 ms maximum pairwise alignment error after post-processing**, over the qualified operating envelope. This is an acceptance requirement, not a demonstrated capability. |
| Live operation | Live timestamps may be provisional. Sub-millisecond feedback latency is not required. |
| Power | Single-cell rechargeable LiPo, **MCP73871 power arbitration and one 3.3 V LDO; no switching converter on the pod**. Dedicated debug pads; never share electrode conductors with MCU pins. |

Planning defaults: ten headsets; custom indoor IR station; 5 m maximum line-of-sight distance and ±30° receiver incidence for initial qualification; one synchronization event per second. These deployment values are assumptions, not user-confirmed range or coverage requirements. Obstructed reception must be detected and flagged; reception through a head or enclosure is not assumed.

Deliverable scope is this specification. Central-station waveform requirements are included so a transmitter can be designed compatibly; a station PCB/BOM, pod schematic/layout, production firmware, and host application are subsequent deliverables.

## 3. Architecture and corrections to v1

```mermaid
flowchart LR
    IR[38 kHz modulated IR station] --> RX[TSOP38238 integrated receiver]
    RX --> CAP[Hardware timer capture]
    CAP --> MCU[STM32L452 Cortex-M4]
    MIC[Digital microphone] -->|SAI + DMA| MCU
    GAS[BME688 or SGP40] -->|I2C| MCU
    ALS[Ambient light] -->|I2C| MCU
    MCU -->|SPI1, two chip selects| MEM[2 x 4-Gbit SPI NAND]
    MCU --> DAC[Timed DAC marker + passive attenuation]
    DAC --> AUX[Muse marker AUX]
    ELEC[Three external electrodes] --> PROT[Low-leakage passive protection]
    PROT --> EEG[Muse electrode AUX inputs]
    MCU <-->|Native USB, docked| HOST[Host configuration / export]
    BAT[Separate protected LiPo] <--> MCP[MCP73871 charger / power arbitration]
    USB[Host USB power] --> MCP
    MCP --> PWR[Single 3.3 V LDO]
    PWR --> MCU
    PWR --> MEM
    PWR --> RX
```

The schematic must correct the following v1 problems:

- STM32L031K6 has no internal DAC and lacks the proposed combination of audio and storage peripherals; its 8 KB RAM also does not support the new recording workload. This is a functional mismatch, not just a pin-count concern. [ST STM32L031K6](https://www.st.com/en/microcontrollers-microprocessors/stm32l031k6.html)
- The IR receiver must remain powered while armed. Turning it off in the default sleep state prevents asynchronous IR detection.
- A timestamp captured after waking or completing protocol decode includes software latency. Capture the electrical edge in hardware and decode later.
- Use MCP73871 for USB/battery **power arbitration** and charging. MCP2210 is a USB–SPI bridge, not a power-path controller; native USB replaces its data-bridge role. Remove VBUS-to-reset bus arbitration so the MCU stays operational while docked.
- Remove all electrical sharing between SWD and electrodes. Firmware “analog mode” does not remove MCU pad capacitance, protection leakage, or reset-time behavior.
- A 3.3 V LDO cannot maintain 3.3 V from a cell discharged to 3.0 V. Rail selection, cutoff, and usable battery capacity must be calculated together.
- Do not treat USB shell, signal ground, electrode reference, and patient bias as interchangeable. Do not bridge proprietary AUX pins using ordinary USB assumptions.
- Audio uses scheduled 100 ms clips every 500 ms. IR reception and timing remain active between clips; deep Stop with every peripheral off is not the recording power model.

## 4. STM32 selection and interface allocation

### 4.1 Selection rationale

Select **STM32L452CEU6**, a Cortex-M4 with DSP/FPU, up to 80 MHz, 512 KiB internal flash and 160 KiB SRAM, in a **7 × 7 mm UFQFPN48**. It has no Arm TrustZone. Use its ordinary SPI controller for storage; no SDMMC driver or memory bus is used. Internal MCU flash remains the firmware store. The L4 family's unused SDMMC peripheral is not an eMMC device or a requirement to use one. [ST STM32L452 datasheet](https://www.st.com/resource/en/datasheet/stm32l452ce.pdf)

The shorter audio schedule allows a smaller RAM budget than the previous U545 design. This choice preserves audio, USB, marker generation and hardware capture while avoiding a BGA MCU and TrustZone configuration. Start CPU characterization below its maximum clock. This remains a pin-allocation proposal, not a completed schematic.

| Candidate | Decision |
|---|---|
| STM32L031K6 | Insufficient RAM and no DAC for this workload. |
| STM32L432KCU6 | Smaller package, but 64 KiB RAM would require a tighter buffering/firmware redesign. |
| **STM32L452CEU6** | Baseline: sufficient proposed RAM and interfaces in QFN48. |
| Previous STM32U545 | Removed; TrustZone and the previous storage architecture are outside the revised scope. |

### 4.2 Proposed simultaneous signal assignment

Use the following proposed allocation, checked against DS11912 pin/alternate-function tables. Final CubeMX, DMA routing and package pin-number verification remain release gates.

| Function | Proposed ports / peripheral |
|---|---|
| IR edge timestamp | PA0, TIM2_CH1, AF1 |
| Marker | PA4, DAC1_OUT1 |
| Audio clock / word select / data | PA8 / PA9 / PA10, SAI1 block A, AF13 |
| Storage clock / MISO / MOSI | PA5 / PA6 / PA7, SPI1, AF5 |
| NAND chip selects 0 / 1 | PB10 / PB13, GPIO; separate pull-ups keep both inactive during reset |
| Shared environmental I2C | PB6 / PB7, I2C1, AF4 |
| Host USB D− / D+ | PA11 / PA12, AF10 |
| Dedicated SWD | PA13 / PA14, NRST, ground, target-voltage sense |
| High-speed crystal | PH0 / PH1 |
| RTC crystal | PC14 / PC15 |
| Battery ADC | PA1; finalize ADC channel in CubeMX |
| Battery divider enable / USB input-limit select | PB0 / PB2, GPIO; PB2 drives MCP73871 PROG2 with a default-low pull-down |
| Status LED / charge status | PB1 / PB11, GPIO |
| Divided host VBUS sense | PB12, GPIO; PA9 remains assigned to audio |

Use hardware SPI with DMA and GPIO chip selects. Pull NAND /WP and /HOLD inactive for standard SPI operation. QSPI is allowed by the requirements but is not wired in this baseline; enabling it requires a revised pin allocation and PCB. Reserve distinct DMA resources for SAI, SPI and DAC. Keep unused interfaces disabled and omit the expansion header.

Follow ST's [STM32L4 hardware guide AN4555](https://www.st.com/resource/en/application_note/an4555-getting-started-with-stm32l4-series-and-stm32l4-series-hardware-development-stmicroelectronics.pdf) during schematic development. Review [ES0387 errata](https://www.st.com/resource/en/errata_sheet/es0387-stm32l451xx452xx462xx-device-errata-stmicroelectronics.pdf) against the purchased silicon revision, especially DMA, SAI, SPI, timers and power modes. Use the normal internal LDO configuration, without external SMPS components.

## 5. IR synchronization and clock model

### 5.1 Optical receiver and transmitter contract

Use **Vishay TSOP38238**, an integrated 38 kHz IR receiver, connected directly to STM32 timer capture. It contains the photodetector, preamplifier, band-pass filter, demodulator and AGC2 control. No external photodiode, transimpedance amplifier or comparator is fitted. Its active-low output timestamps burst detection; event-ID decoding remains MCU work. [Vishay TSOP38238 datasheet](https://www.vishay.com/docs/82491/tsop382.pdf)

The TSOP38238 is selected for its greater sensitivity and link margin. Its datasheet gives approximately 0.08–0.12 mW/m² typical minimum irradiance for common codes, compared with 0.4 mW/m² for the previous TSSP4038 candidate under its test conditions. Those figures are not directly guaranteed range for this station, but they justify qualifying the TSOP38238 as the baseline for the 5 m deployment.

The AGC2 stage makes receiver threshold and first-edge timing dependent on ambient IR, signal level and recent optical history. Deterministic delay can be calibrated, but AGC-dependent residual variation cannot be assumed away. Qualification must sweep distance, angle, transmitter power, sunlight and artificial-light interference, and must include preceding valid, invalid and interfering bursts. The choice is accepted only if the complete fleet still meets the §5.3 timing budget.

Keep the receiver powered while armed. Provide local 100 nF and 4.7 µF decoupling and a series-supply resistor footprint; start at 100 Ω and verify supply minimum during load/noise testing. Capture the falling output edge as the event timestamp and rising edge for width validation. Account for module delay: the datasheet's illustrated 7/f0 to 13/f0 interval is about **184–342 µs at 38 kHz under its test conditions**, not a guaranteed fleet-wide residual. The nominal 100 µs residual allocation remains provisional and requires calibration plus worst-case AGC qualification. Do not subtract one typical delay and declare sub-millisecond EEG accuracy.

The leaded module body is approximately **5.0 × 6.95 × 4.8 mm**, with pin order 1 = OUT, 2 = GND, 3 = VS and 2.54 mm pitch. Place it at the board end and verify formed leads, optical axis and enclosure clearance. Its package fits the board-outline concept, but is not a low-profile SMD part; assembly thickness remains unspecified. [Vishay package drawing](https://www.vishay.com/docs/82491/tsop382.pdf)

Proposed station protocol for qualification:

- 940 nm light **modulated at 38 kHz**, one frame per second; station timestamps the first carrier edge and verifies optical emission with a reference detector. A bare unmodulated flash is not the receiver input protocol.
- At least 100 ms optical idle before a frame so the AGC begins from a defined protocol state. A **32-carrier-cycle initial burst (about 842 µs)** defines the synchronization event. Capture both edges of the demodulated output.
- After a 2 ms gap, send a pulse-distance-coded carrier envelope containing protocol version (8 bits), session ID (32 bits), event counter (32 bits), and CRC-16/CCITT-FALSE (16 bits, polynomial 0x1021, initial 0xFFFF, no reflection, final XOR 0). Fields and bits are sent most-significant first. Each bit uses a **16-carrier-cycle burst** followed by **16 cycles off for 0** or **32 cycles off for 1**. Thus every carrier burst is 16 cycles and every following gap is at least 16 cycles, satisfying the TSOP38238's published AGC2 constraints without merged Manchester half-bits. Decode after accounting for output inversion and burst-edge delay, then validate the complete envelope on hardware. This payload takes approximately 74–111 ms depending on data, within the one-frame-per-second schedule.
- Timestamp the initial edge before validating the payload. A bad CRC does not become a valid sync event. Event counter and session ID prevent false matching after a missed pulse or restart.
- Store station-side event IDs/timestamps for offline joins. The first implementation uses one station; multiple emitters driven by that station must be measured for skew.

This protocol is a proposed engineering default, not a receiver-tested standard. Test against room-light flicker, other IR remotes, and Athena's own optical emissions. Check for interference in both directions if fNIRS/PPG is recorded. Start with the receiver's integrated optical filtering; qualify any additional aperture/window against coverage. Do not assume the module exposes an analog saturation diagnostic: malformed/missing frames are reported as invalid reception.

### 5.2 Timestamp and marker path

Maintain a monotonic timer domain with **1 µs or finer ticks**. Use a crystal-derived clock with a design allowance of ±20 ppm per pod over the qualified temperature range. Hardware capture stores the receiver-output edge count independently of interrupt latency; optical detection delay is calibrated separately. Extend counter wrap to 64 bits with an overflow-safe implementation; a 32-bit 1 MHz timer wraps in about 71.6 minutes.

While recording, retain the capture timer and audio clocks. CPU Sleep/WFI between DMA work is acceptable. Stop mode is allowed only after proving the required clock/peripheral path remains operational; do not assume an APB timer runs in Stop because an EXTI can wake the CPU.

Recognize a provisional frame start only after the required idle interval; payload edges must not retrigger markers. On each provisional frame-start edge, schedule the marker at a fixed **2 ms delay** from the captured count. Use timer-triggered DAC/DMA, not a GPIO toggle after protocol decode or a blocking ISR. Log the actual marker-start count, even when a frame subsequently fails CRC. Verify timer-trigger routing in the reference manual/CubeMX; the fixed-delay path is a release gate. If a scheduling deadline is missed, mark the event invalid rather than emitting a marker with an unreported delay.

Start bench characterization with a **100 ms, four-cycle 40 Hz sine burst with a Hann envelope**, generated at 4 ksample/s around a steady DAC midpoint. Markers remain distinguishable from the constant baseline after AC coupling. This is an initial template, not a claimed optimum for Athena. Store its version, amplitude calibration, and measured transfer delay. Validation may change the template, but must preserve explicit event-to-marker timing.

### 5.3 Offline alignment and error budget

Each headset has at least two relevant clocks: the pod timer and Muse EEG sampling clock. Shared IR only aligns pod clocks. Repeated AUX markers provide the missing connection to the Muse samples. Each clip’s first audio sample is mapped to the same pod timer using a hardware timing anchor; do not timestamp audio using delayed buffer-write completion times.

OpenMuse reports Athena EEG at 256 Hz, or **3.90625 ms between samples**. Nearest-sample thresholding therefore cannot establish 500 µs alignment. Fit the measured marker template with sub-sample phase estimation, calibrate stable channel delay, and validate against independent electrical/optical ground truth. Interpolation does not create new EEG bandwidth. [OpenMuse Athena documentation](https://github.com/DominiqueMakowski/OpenMuse)

Host processing shall retain original data and:

1. Match validated station/pod events by session and counter.
2. Detect the marker template in the unmodified AUX channel and associate it with logged marker-start counts.
3. Fit robust local clock mappings from pod ticks to station time and Muse sample index to pod ticks. Treat resets and missing EEG samples as explicit discontinuities.
4. Export corrected sample timestamps and uncertainty. Resampling to a shared EEG grid is an optional derived output, never an overwrite of raw recordings.
5. Flag ambiguous/missing markers and unbounded holdover. Default to invalid synchronization after 5 s without usable anchors; recovered offline fits may requalify an interval only with a bounded error estimate.

Proposed **pairwise worst-case residual allocations**, after calibrating deterministic delays:

| Contribution | Target allocation |
|---|---:|
| Optical receiver variation and station emitter skew | 100 µs |
| Timer capture, timer extension, marker scheduling | 20 µs |
| Relative crystal drift across a 1 s anchor interval | 40 µs |
| Muse marker transfer calibration and sub-sample fit | 300 µs |
| Mapping/numerical margin | 40 µs |
| **Total target** | **500 µs** |

These are budgets, not component measurements. Evaluate pairwise maxima, not just one device against a reference or RMS jitter. Require ≤1 ms for all valid intervals in the specified test envelope; report errors, percentiles, and rejected intervals. If Muse-side fitting cannot meet this bound, v2 timing qualification fails even if IR capture is accurate to a microsecond.

## 6. Muse AUX, electrodes, and EEG signal integrity

### 6.1 Connector and reference verification

The repository's [hardware notes](hardware_spec.md) cite [Mind Monitor's FAQ](https://mind-monitor.com/FAQ.php) for AUX contacts 8, 10, 3, and 2. The FAQ could not be retrieved during this review. Consequently, retain **logical** assignments E1/E2/E3/MARKER, but **do not release the v1 numeric-to-USB-contact mapping as verified**.

Before connecting the finished accessory, establish an Athena-specific contact table containing connector orientation, A/B designation, channel identity, signal reference, permissible common-mode/differential voltage, impedance, and behavior while off/charging. Verify with documentation, continuity measurements on an appropriate breakout, and current-limited bench signal injection. Never measure continuity through a person.

Use a connector exposing all required contacts: a common 16-contact USB2 connector may omit the contacts used as AUX. No automatic shorting of mirrored contacts, AUX pins, CC, VBUS, or shell is allowed. A keyed/fixed orientation is acceptable until reversible operation is independently verified. Ground shell connections must follow the measured Athena interface, not the v1 “shell equals reference” assumption.

Keep two interfaces distinct:

- **Muse interface:** proprietary electrode/marker wiring; no charging or host USB traffic routed through it.
- **Host USB interface:** ordinary USB device port for charging/configuration/export, with its own VBUS protection and CC resistors if a Type-C receptacle is used.

Recording uses battery power. Mechanically prevent host/debug attachment while the electrode/Muse harness is connected, for example with a keyed removable harness covering the service contacts. VBUS firmware detection alone is not isolation. No USB charging or earth-referenced debugging during worn recording; any future simultaneous mode needs a separately engineered isolation design.

### 6.2 Passive electrode path

Electrodes route through passive protection to Muse; no MCU pad, test LED, multiplexer, DAC, or pod ADC touches these three signal nets. Provide separate SWD pads. Do not add a driven reference/bias electrode or connect an electrode to digital ground without verifying Athena's reference topology.

Protection selection must consider input voltage, fault current, leakage over temperature, capacitance, and the headset's existing protection. A “3.6 V ESD diode” is not a sufficient specification. Initial **added leakage target ≤10 pA per input under normal bias**, equivalent to ≤1 µV offset through a 100 kΩ source; explicitly budget board contamination and connector leakage as well as devices. If available protection cannot meet this target, characterize the resulting error rather than hiding it behind a typical room-temperature rating.

Size series resistance and RF filtering against both fault requirements and noise. For example, a 10 kΩ resistor contributes approximately 0.129 µV RMS over 100 Hz at 300 K, from sqrt(4kTRB); this calculation does not establish patient protection. Preserve channel symmetry and avoid shunt capacitance that changes the intended EEG response.

TI's [ADS1299 layout guidance](https://www.ti.com/lit/ds/symlink/ads1299.pdf) and [EEG frontend evaluation guide](https://www.ti.com/lit/ug/slau443b/slau443b.pdf) inform segregation of digital activity, input conditioning, and reference routing. They are design references, **not instructions to add an ADS1299** or copy its bias circuit onto the Muse accessory.

### 6.3 Marker attenuation

Attenuate the DAC before the Muse connector. Keep volt-level traces and any active buffer in the digital/marker area. Start bench work with two passive stages, each **100 kΩ series / 1 kΩ shunt**, referred to the **verified marker return**. For an unloaded output and ideal source, including interstage loading:

```text
Vout / Vdac = 1 / 10301
3.3 V full-scale -> 320.36 µV maximum DC output
1.65 V DAC midpoint -> 160.18 µV baseline
0–3.3 V waveform -> up to ±160.18 µV about that baseline
```

These are proposed starting values and a calculation, not certified Muse input limits. Recalculate with the real DAC drive capability, protection network, tolerances, and measured AUX impedance. Use 0.1% low-tempco resistors for the attenuator; verify offset, signal-to-noise ratio, and crosstalk before increasing amplitude. Analyze startup, reset, open return, and single-component faults. The passive network must bound the signal independently of firmware; any required DC blocking depends on the measured interface.

### 6.4 PCB requirements

- Use a four-layer layout as the initial stackup: components/signals, uninterrupted ground reference, power/slow signals, components/signals. The QFN/WSON baseline requires no BGA escape; verify fabrication capability and courtyards before committing footprints.
- Reserve a quiet region at the Muse/electrode end. Keep microphone clocks, SPI NAND, USB, oscillators, LEDs, and charger at the other end. Do not route digital clocks beneath or parallel to electrode traces.
- Use placement and local return paths on a continuous ground reference; do not cut an arbitrary analog/digital ground moat. Sensitive electrodes are signals, not return conductors.
- Route short protected electrode traces without digital test stubs. Place appropriate entry protection at the connector. Keep high-voltage DAC nodes away from final attenuated output and electrode lines.
- Keep high-current storage/charger loops local to their decoupling. Use the lowest GPIO slew rate that passes timing. Provide source-series clock damping footprints and determine values during signal-integrity testing.
- Clean flux and validate leakage after cleaning and humidity exposure. Keep microphone, gas-sensor, and optical apertures free of coating/adhesive. Keep gas sensing away from charger heat and enclosure outgassing.
- Do not add a driven guard without a verified reference driver. Shielding strategy must be checked for loading and return-current effects.

Proposed added-noise acceptance: ≤1 µV RMS over 1–100 Hz relative to the passive harness baseline, with no clipping and ≤1 µV peak marker-correlated artifact on non-marker channels under representative source impedances. These are engineering targets requiring characterization, not claims about Athena's intrinsic noise.

## 7. Audio and environmental processing

### 7.1 Audio

Use a digital microphone and SAI DMA, avoiding an analog microphone trace through the EEG area. **ICS-43434 is a finite-fleet/prototype candidate**, because LCSC has stock and its high-performance sample-rate range includes 32 kHz. It emits 24-bit I2S; convert to the agreed 16-bit storage format with documented fixed scaling, rounding/dither policy, and saturation. Do not use automatic gain changes in the raw record. [TDK microphone datasheet hosted by LCSC](https://atta.szlcsc.com/upload/public/pdf/source/231023/DS-000069-ICS-43434-v1.2-8194c7772d771e21a553109502704f97.pdf)

**Lifecycle limitation:** TDK's January 2026 discontinuation notice includes ICS-43434. Existing LCSC stock is not evidence of ongoing manufacture. It may support the ten-device build, but is not the long-term production recommendation. T5848 is an I2S alternative listed at LCSC but currently unavailable; its supply/interface changes require a new electrical check. A production microphone remains a procurement gate. [TDK PCN-000772, manufacturer notice hosted by a distributor](https://www.mouser.com/PCN/TDK_PCN_000772.pdf)

For the I2S candidate, use 32-bit left/right slots at 32 kHz: 64 clocks/frame gives **2.048 MHz BCLK**. DMA may receive both slots, creating **256,000 bytes/s** before selecting one channel and packing 16-bit samples. The packed rate during capture is **64,000 bytes/s**, averaging **12,800 bytes/s** across the 20% duty cycle. Size active DMA buffers from the raw rate, not the session average.

Onboard work consists of channel extraction, fixed-point conversion, clipping/drop counters, optional one-second RMS/peak summaries, sensor compensation, and event framing. Raw samples remain available for host analysis. Keep scheduled audio DMA and IR capture work ahead of USB, storage bookkeeping, and optional DSP. A PDM substitution requires filter/decimation validation; it is not a wiring-only replacement. [ST AN5027](https://www.st.com/resource/en/application_note/an5027-interfacing-pdm-digital-microphones-using-stm32-mcus-and-mpus-stmicroelectronics.pdf)

Schedule clip starts at session offsets 0 ms, 500 ms, 1,000 ms, and so on, using the pod clock; retain exactly 3,200 consecutive samples per clip. The 400 ms gaps are intentional and must remain explicit in exported timing. Per-second audio summaries describe only the two captured windows, not the unobserved interval.

The initial implementation may keep microphone clocks/DMA running and retain only scheduled windows. For lower power, qualify microphone standby and clock gating between clips: start clocks early enough for datasheet startup/settling, discard invalid startup samples, and preserve the full 100 ms valid window. Measure this overhead before claiming power savings. IR capture and 1 Hz environmental schedules continue through all audio gaps.

### 7.2 Gas sensor choice

| | BME688 | SGP40 |
|---|---|---|
| Output to preserve | Gas resistance, temperature, humidity, pressure, heater/profile status | Raw gas signal and validity; optional vendor VOC Index |
| Interpretation | Broad gas response / VOC-related environmental proxy; not compound-specific concentration | Relative VOC response/index, not selective gas concentration |
| Compensation | Environmental channels integrated | Humidity compensation benefits from measured temperature/RH; do not assume these are measured by the SGP40 itself |
| Cadence constraint | Configure forced measurements and a heater profile that actually finishes each second | Maintain vendor measurement cadence and algorithm state; avoid repeated cold-start sampling |
| Procurement choice | **Baseline**, due to verified LCSC stock | Allowed alternative; current purchasability and compensation approach must be resolved |

For the BME688 baseline, log fresh raw/compensated sensor quantities at 1 Hz using the vendor driver. Begin characterization with a 320 °C / 100 ms heater step once per second; this is an engineering trial profile. Record the configured profile and valid/stable bits. Validate conversion timing, thermal recovery, sensitivity, and current before fixing the profile. Do not label gas resistance as ppm VOC.

BSEC/IAQ is **optional**, not required to retain raw environmental measurements. If added, use a supported BSEC cadence and label output age; repeating an old index in a 1 Hz log is not a fresh gas measurement. Do not use the advertised ultra-low-power current of a slower mode as the 1 Hz power estimate. Bosch distinguishes low-power, ultra-low-power, and gas-scan modes. [Bosch BME688 documentation](https://www.bosch-sensortec.com/en/products/environmental-sensors/gas-sensors/bme688)

For an SGP40 build, preserve raw readings and run the vendor algorithm only with its documented sampling/conditioning behavior. Constant assumed temperature/RH must be stored as assumptions, or an additional LCSC-sourced compensation sensor must be qualified. SGP40's stated operating current is about 2.6 mA at 3.3 V; it is not a negligible sleep load. [Sensirion datasheet](https://sensirion.com/resource/datasheet/sgp40)

### 7.3 Light and scheduling

Use VEML6030, configure integration to finish within each 1 s epoch, and retain raw counts, gain/integration settings, and saturation state alongside converted lux. Associate time with the integration interval/midpoint, not only I2C-read completion. Test heater/microphone/flash activity for measurement bias. [Vishay VEML6030](https://www.vishay.com/docs/84366/veml6030.pdf)

Use a scheduled state machine, not blocking conversion delays. Timestamp gas acquisition and light integration separately. Sensor failure sets an invalid/stale flag; it must not stop IR or audio. Reference I2C pull-ups to the common 3V3_SYS rail; do not add a separately switched sensor supply in the baseline. Sensors remain powered as needed during recording; use their supported idle modes between measurements.

## 8. Storage, RAM, and record contract

### 8.1 Capacity

All GB/MB below are decimal; KiB means 1024 bytes, MiB means 1,048,576 bytes, and GiB means 1,073,741,824 bytes. A 16-hour session is 57,600 seconds.

| Record | Rate / allocation | 16-hour allocation |
|---|---|---:|
| Audio | 3,200 samples/clip × 2 bytes × 2 clips/s | **737,280,000 bytes** |
| Environment | 32 bytes/s combined; includes readings/configuration/validity | 1,843,200 bytes |
| IR events | 32 bytes/event at 1 event/s | 1,843,200 bytes |
| Audio clip timing records | 32 bytes/clip × 2 clips/s | 3,686,400 bytes |
| **Subtotal** | | **744,652,800 bytes** |
| Headers, CRCs, manifests, faults, optional summaries | Budget an additional 32 MB | 32,000,000 bytes |
| **Session planning total** | | **776,652,800 bytes** |

Require **0.85 GB free user space** before recording; report available duration based on actual good-block log capacity after reserves. Do not overwrite existing sessions automatically. Invalid optical-edge storms must be counted/rate-limited rather than generating an unbounded log.

Use **two Winbond W25N04KVZEIR** devices on one standard SPI bus with independent chip selects. Each is 4 Gbit (512 MiB), operates from the common 3.3 V rail, and uses an **8 × 6 mm WSON8** package. Orient the 6 mm dimension across the board. Total raw main-array capacity is **1,073,741,824 bytes (1 GiB)**. One device is insufficient. [Winbond datasheet hosted by LCSC](https://datasheet.lcsc.com/datasheet/pdf/7d75e72a5273e6ab1578062270e03352.pdf?productCode=C5342170)

Allocate **64 MiB total** for factory-bad blocks, grown-bad-block replacements, management metadata and update staging, leaving **1,006,632,960 bytes** for session logs, including record framing. The two devices contain 8,192 blocks of 128 KiB; the datasheet minimum of 4,016 valid blocks per device permits up to 160 initial bad blocks across the pair. Within the 512-block reserve, provision 32 blocks for management, 32 for updates and the remainder for bad blocks/replacements. Check actual good capacity and reserve health before every session; reject recording if either limit fails. Never count spare/OOB bytes as audio capacity.

Start at **8 MHz standard SPI**, with a raw transfer ceiling of 1 MB/s versus 12.8 kB/s average PCM and 64 kB/s during capture. Command and NAND busy times reduce that ceiling. Raise clock speed only after signal-integrity testing. Use explicit page/cache operations; no memory-mapped execution, eMMC commands, SD protocol or parallel NAND controller.

This simplifies the MCU and wiring but introduces NAND-management firmware. **On-chip ECC does not provide wear leveling or bad-block management.** Use an append-only page log with bounded block-level metadata, rather than a general sector-translation layer or FAT directly over raw NAND. The K-series has no automatic bad-block remapping to rely on. [Winbond technical FAQ](https://www.winbond.com/hq/support/faq/technical/?__locale=en)

Driver and log requirements:

- Scan and preserve factory bad-block markers before any erase; retain redundant, versioned management records. Persist erase counts in flash with a bounded RAM cache and rotate reusable blocks between sessions, including management blocks. Use a compact bad-block bitmap; do not allocate a page-level map for the entire device.
- Enable on-chip ECC and inspect its status for every page read, including export and update verification. Check program/erase failure status; quarantine failed blocks, migrate recoverable committed data and report uncorrectable records explicitly. CRC supplements ECC; it does not replace it.
- Program pages once, in ascending order within each block. Pre-erase sufficient good blocks before recording and maintain an erased-block queue. Do not erase live session data to make room without an explicit user deletion.
- Pack records across 2,048-byte pages, with at most 16 bytes of page framing. Do not pad every 6,400-byte clip to four whole pages: that would waste capacity. Page framing consumes approximately 6 MB per session and fits within the existing 32 MB allowance; management/update reserves are separate.
- Use page-buffered ECC reads, not a high-speed read mode that bypasses ECC. Recovery must distinguish a complete CRC-valid record from a torn final page and retain the last committed records.

These are design requirements, not completed firmware. Qualify the exact device's program/erase ordering, ECC status decoding and power-loss behavior before schematic/firmware release.

### 8.2 RAM allocation and sustained-write requirements

| Purpose | Starting allocation |
|---|---:|
| Packed PCM ring | 64 KiB |
| Raw I2S DMA ping-pong buffers | 16 KiB |
| NAND page buffers and block-management state | 8 KiB |
| DSP, sensor state, marker buffers, event queues | 16 KiB |
| Stacks, USB, log control and application state | 40 KiB |
| **Allocated total** | **144 KiB** |
| **Unallocated margin within 160 KiB** | **16 KiB** |

The PCM ring holds **10 complete clips** (64,000 bytes), approximately **5 seconds of scheduled arrivals**. During capture, data still arrives at 64,000 bytes/s. A 16 KiB raw stereo-slot DMA buffer holds **64 ms** at 256,000 bytes/s; process each 8 KiB half within **32 ms**. Validate SRAM-bank/DMA accessibility and measure stacks; retain at least 16 KiB unallocated after the real linker map. Do not add BSEC or a large translation table without revisiting this budget. No external SRAM is required by the proposed allocation.

Use page-aligned asynchronous SPI transactions and bounded queues. Require worst-observed write/service stalls <1 s and sustained committed throughput ≥32,000 bytes/s under the actual access pattern, including near-full/aged media and bad-block replacement. This exceeds twice the average record input while the ring absorbs capture bursts. Service IR/audio while NAND is busy; do not spin in a blocking interrupt. If qualification fails, adjust buffering or select another permitted SPI/QSPI memory; never discard samples silently.

### 8.3 Persistent records and interruption handling

- Organize the on-device append-only log into **10-minute wall-clock segments**, each containing up to 1,200 clips. During USB export, reconstruct a packed PCM WAV containing 7.68 MB of audio (120 s of captured sound) per segment; no on-device FAT filesystem is required. Its mandatory sidecar maps every clip to its acquisition time and file offset; WAV playback alone concatenates clips and does not represent elapsed time. Host analysis must preserve the 400 ms gaps, not label concatenated samples as continuous audio.
- Store device/session ID, firmware version, sensor identity, audio format, clock configuration/calibration, and marker template version in the manifest.
- Each 32-byte clip record contains a 64-bit clip-start timer tick, 64-bit first stored sample index, 32-bit clip sequence number, 32-bit sample count, 32-bit flags and 32-bit CRC. File offsets follow from the segment manifest and sample index. Stored indices are contiguous in the file, not in wall-clock time; derive time within a clip using the calibrated audio clock. Environmental records preserve acquisition time, raw values, configuration, and validity. IR records preserve event/session IDs, captured edge and marker-start ticks, and decode/overflow status.
- Use explicit little-endian versioned binary records with length and CRC; do not serialize compiler structs or pointers. Export readable CSV/JSON companions on the host.
- Append committed-length/checkpoint records at least once per second, packing them into the normal page stream. Commit full pages continuously; carry the unfinished page into the next clip rather than padding each checkpoint. At a clean stop, program the final partial page once with padding. Recovery scans forward from the latest valid checkpoint and accepts only complete records; qualify at most one second of uncommitted tail loss on abrupt interruption. Preserve previous sessions and record a new boot epoch.
- Brownout detection must leave time to finish outstanding NAND programs, check status and append the final commit if supply permits. Never start an erase during shutdown. Abrupt-removal tests must prove recovery even when a final commit is impossible; on-chip ECC and record CRCs do not by themselves establish power-fail safety.
- On imminent overflow, low power, or full media, stop with an explicit error and preserved committed data. A missed clip, short clip or unreported loss within a capture window fails qualification; the scheduled 400 ms gaps are expected.

## 9. Power architecture and 16-hour battery budget

### 9.1 Rails and charger

Use **MCP73871T-2CCI/ML** for single-cell charging and hardware USB/battery power arbitration. It prioritizes the system load and allocates remaining input current to charging; firmware does not switch power sources. The `2` variant charges to 4.2 V. The v1 MCP73831 needs external load-sharing circuitry; MCP2210 is a USB–SPI bridge and cannot perform power arbitration. [Microchip MCP73871](https://www.microchip.com/en-us/product/mcp73871), [Microchip load-sharing application note](https://ww1.microchip.com/downloads/en/Appnotes/01260B.pdf)

Connect host VBUS to MCP73871 IN, the protected cell to VBAT, and OUT to **one TLV75533PDBVR 3.3 V, 500 mA LDO**. MCP73871 OUT is a power-path output, not a regulated 3.3 V supply: it follows the available source and can approach USB voltage. The LDO is therefore still required. No separate digital, analog or USB LDO is fitted.

| Rail | Loads | Regulation / behavior |
|---|---|---|
| 3V3_SYS | MCU VDD/VDDA/VDDUSB, both SPI NAND supplies, microphone, environmental sensors, IR receiver and marker circuitry | Single TLV75533PDBVR from MCP73871 OUT. Local decoupling and RC/ferrite filtering where appropriate; filtered branches are not separately regulated rails. |

The passive electrode inputs do not require an analog supply. Protect EEG integrity through placement, return paths, attenuation and measured noise performance (§6). Locally filter the receiver supply and MCU analog/marker supply as permitted by ST. Disable the USB peripheral when undocked; VDDUSB can remain on the common 3.3 V rail. Check supply sequencing, filter-induced voltage drops, and back-power through signal pins.

Program MCP73871 charge current, termination and input limits for the selected cell and permitted USB source; include cell temperature sensing and protection. In USB mode use the 100 mA input limit before enumeration, and raise it only when the host permits the configured higher draw (up to 500 mA). Budget startup/system current and charge sharing under both limits. Validate source handover without a reset or storage corruption. Battery-backed peak support does not authorize excess USB draw.

A shared 3.3 V rail simplifies the circuit but reduces usable cell discharge compared with 3.0 V. Use **3.6 V loaded-cell voltage as a provisional stop threshold**, then establish the final value from worst-case power-path loss, LDO dropout, cell/wiring sag and tolerances; it may need to be higher. The TLV75533 lists up to 238 mV dropout at 500 mA, leaving little additional margin at that provisional threshold. Do not claim regulation down to a 3.0 V cell. [TI TLV755P datasheet](https://www.ti.com/lit/ds/symlink/tlv755p.pdf)

Validate effective output capacitance, stability, startup and load steps against actual NAND program/erase peaks. At 250 mA, illustrative LDO dissipation is **0.225 W at 4.2 V input**, or **0.425 W at 5.0 V input**; 250 mA is a test point, not a verified storage maximum. Include charger dissipation in docked thermal tests and keep heat away from gas sensing and EEG contacts. A 500 mA rating alone does not establish thermal suitability on this board.

Gated battery sensing must switch the divider without leaving the high-side FET partially on: a 3.3 V GPIO cannot reliably turn off a P-FET whose source is a 4.2 V cell. Use a proper gate-level stage or qualified switch. Include settle time and ADC acquisition effects. Quote a leakage budget rather than claiming physically zero current.

### 9.2 Operating states

| State | Behavior |
|---|---|
| Off/storage | Hardware power isolation or verified ship mode; account for cell protection/charger leakage. |
| Armed/recording | Receiver, capture clock, audio/DMA, storage and sensor schedules active; CPU sleeps between work. LED normally off. |
| Fault/low battery | Commit status and stop cleanly; never silently continue below rail limits. |
| Docked | Electrode/Muse harness removed; charge, export, configure, or update via USB. MCU remains running. |

### 9.3 Preliminary current and capacity calculation

The following are **engineering allocations, not measured currents or a datasheet-backed worst-case bound**. They retain the previous numerical allocations as planning placeholders for the replacement MCU and two NAND devices, with 1 Hz gas operation; these are not measurements of the new parts. Do not multiply total system current by 20%: IR, clocks, sensors and idle loads remain, and microphone startup/storage overhead must be measured. Replace every allocation with measured state/duty values for the new clip schedule during bring-up before reducing battery capacity.

| Load, battery-current-equivalent through the LDO | Nominal allocation | Stress allocation |
|---|---:|---:|
| MCU, clocks, DMA, processing | 6.0 mA | 12.0 mA |
| Two SPI NAND devices combined, including program/erase/idle | 8.0 mA | 25.0 mA |
| Integrated IR receiver and marker circuitry | 0.8 mA | 1.0 mA |
| Microphone | 0.6 mA | 1.0 mA |
| Gas sensor/heater | 3.0 mA | 3.0 mA |
| Ambient light | 0.2 mA | 0.5 mA |
| LDO/charger quiescent loads, LED duty, sensing and leakage | 0.3 mA | 0.5 mA |
| **Total average** | **18.9 mA** | **43.0 mA** |

Using illustrative usable-discharge fraction 0.70 and aging/temperature capacity factor 0.80:

```text
Cnominal >= Iaverage × 16 h / (0.70 × 0.80)
18.9 mA -> 540.00 mAh
43.0 mA -> 1228.57 mAh
```

Start mechanical/energy planning with a **protected approximately 1300 mAh cell**, mounted separately. This is not a verified LCSC battery selection or a runtime guarantee. The 0.70 usable fraction is a conservative planning assumption, not a measured discharge result. The usable fraction depends strongly on the 3.6 V stop threshold, cell impedance and temperature. At 1300 mAh, the stated factors permit about 45.5 mA average for 16 hours; if measured consumption exceeds that, increase capacity or reduce hardware consumption without changing the agreed audio coverage.

Do not apply buck-converter efficiency formulas to LDO battery current: to first order input current equals output current plus quiescent current. Record peak currents separately from averages. A suitable LCSC-sourced cell, connector, protection, and thermal arrangement are release gates.

## 10. Host interface and firmware organization

Use native USB FS with MCU-owned SPI storage. Reconstruct/export files from the append-only log through a framed USB CDC protocol; the web companion may use Web Serial on supported browsers, with a desktop serial exporter as fallback. Keep host access mediated by firmware; do not expose raw writable NAND to the host. USB electrical design follows the exact STM32 supply/ESD requirements.

Control operations: read device/status/manifest, list sessions, read file ranges with integrity checks, set next-session configuration, and upload/verify a firmware image. Reject unsupported audio formats; the baseline remains 32 kHz/16-bit mono. Store configuration atomically with version and CRC.

Reserve internal flash for a recoverable bootloader and application. Stage updates in the reserved SPI NAND area, verify the complete image and target identity before installation, and retain a recovery path over dedicated SWD/verified ROM boot interface. Internal-flash fit and interrupted-update recovery must be tested; execute firmware from internal flash, not SPI NAND.

Separate firmware responsibilities into capture/clock, audio DMA/packing, sensor state machines, storage writer, and dock services. No storage/log operations inside timing ISRs. Use watchdog supervision and report queue high-water marks, DMA overrun, storage latency, stale sensors, invalid IR frames, and reset cause in the session diagnostics.

USB FS extraction time is material: exporting roughly 777 MB at an assumed 0.5–1.0 MB/s takes approximately **13–26 minutes**. These are throughput scenarios, not measured speeds; standard-SPI NAND access and ECC checks may reduce throughput below this range. Include progress/resume support. Faster export would require a separately qualified architecture rather than an assumed USB-HS capability.

## 11. Relevant prior work and limits of inference

The authors of [A scalable and robust system for audience EEG recordings](https://d-nb.info/1284288994/34) connected a photodiode to an older Muse AUX input and used a pulse-template convolution to identify events. They also observed contamination of a nearby EEG channel. This supports repeated in-stream optical markers and explicit coupling tests, but does not validate Athena wiring, allowable voltage, or sub-millisecond alignment. Do not copy the paper's photodiode voltage into Athena.

[OpenBCI's external-trigger interface](https://docs.openbci.com/Cyton/CytonExternal/) puts event information into the acquisition stream, connecting stimulus events to biosignal samples. Its digital trigger path is different from Athena's analog AUX path; the useful precedent is the shared acquisition timeline, not circuit compatibility.

[LSL's synchronization documentation](https://labstreaminglayer.readthedocs.io/info/time_synchronization.html) distinguishes host clock correction from external-device clock mapping. Use LSL if useful for data transport, but do not treat corrected Bluetooth reception timestamps as proof of Muse sampling-time accuracy. The AUX marker remains the physical timing bridge.

## 12. LCSC procurement register

**MCU and storage checked 2026-09-17; other entries retain the 2026-09-16 LCSC snapshots.** Counts/prices are not reservations and some pages are cached. Prefer direct LCSC stock; none of the rows below qualifies an unspecified “Other Suppliers” substitute. Exact manufacturer and suffix matter. Manufacturer specifications govern electrical design when catalog fields conflict.

| Function / status | Exact candidate and LCSC link | Package / dimensions | Observed supply and qualification |
|---|---|---|---|
| MCU baseline, qty 1 | ST STM32L452CEU6 — [C222355](https://www.lcsc.com/product-detail/C222355.html) | UFQFPN48, 7 × 7 mm | Direct detail reports 312. Cortex-M4, no TrustZone; verify full pin/DMA assignment. |
| SPI NAND baseline, **qty 2** | Winbond W25N04KVZEIR — [C5342170](https://www.lcsc.com/product-detail/C5342170.html) | WSON8, 8 × 6 mm | Direct detail reports 3,152. Each 4 Gbit / 512 MiB; two required. Qualify ECC, bad-block handling, capacity reserve and interruption recovery. |
| Gas baseline | Bosch BME688 — [C3664478](https://www.lcsc.com/product-detail/C3664478.html) | LGA8, 3 × 3 × 0.93 mm | Reports 1,207. Validate 1 Hz heater profile and current. |
| Gas alternative | Sensirion SGP40-D-R4 — [C2874215](https://www.lcsc.com/product-detail/C2874215.html) | DFN6, 2.44 × 2.44 × 0.85 mm | LCSC-hosted datasheet/listing identified; detail availability could not be confirmed. |
| Light baseline | Vishay VEML6030 — [C132182](https://www.lcsc.com/product-detail/C132182.html) | 2 × 2 × 0.87 mm | LCSC localized detail reports stock; recheck exact order quantity. |
| Finite-fleet microphone | TDK ICS-43434 — [C5656610](https://www.lcsc.com/product-detail/C5656610.html) | 3.5 × 2.65 × 0.98 mm | Reports 4,839; **manufacturer discontinuation applies**. Limit to documented finite-fleet/prototype use. |
| Long-term microphone candidate | TDK MMICT5848-00-012 — [C20344623](https://www.lcsc.com/product-detail/Microphones_TDK-InvenSense-MMICT5848-00-012_C20344623.html) | Datasheet nominal 3.5 × 2.65 × 0.98 mm; catalog field inconsistent | Not available now. Verify supply, clocking and mode at 32 kHz before substitution. |
| Integrated IR receiver | Vishay TSOP38238 — [C141632](https://www.lcsc.com/product-detail/C141632.html) | SIP-3, 2.54 mm pitch; body approximately 5.0 × 6.95 × 4.8 mm | Selected for higher sensitivity; LCSC direct listing showed substantial stock on 2026-09-20. Qualify AGC-dependent first-edge timing, coverage, burst compatibility and lead/enclosure fit. |
| Single shared LDO | TI TLV75533PDBVR — [C404027](https://www.lcsc.com/product-detail/C404027.html) | SOT-23-5 | Reports 57,715; MOQ 5. 3.3 V, 500 mA; dropout, load-step and thermal qualification required. |
| Charger / power arbitration | Microchip MCP73871T-2CCI/ML — [C511310](https://www.lcsc.com/product-detail/C511310.html) | QFN20 exposed pad, 4 × 4 mm | Reports 2,525. Exact 4.2 V variant; configure USB input and cell-specific charge limits. |

This is a **candidate procurement register, not a complete purchase BOM**. Unselected required groups are: cell/protection/NTC, battery and electrode connectors, full-contact Muse mating connector, host connector/service contacts, HSE/LSE crystals and load capacitors, USB protection, electrode protection, battery-divider gate stage, LEDs, all resistors/capacitors, and any optical filter. Each needs exact LCSC C-number, quantity, tolerance/rating, package drawing, and stock/lead-time check in the schematic BOM. No unverified C-number is invented to make this list appear complete.

Select at least 12 sets of critical components for a ten-device fleet plus bring-up spares when supply permits: this means at least 12 MCUs and **24 NAND chips**. Do not change to a wider package, reduced recording duration, storage capacity below the revised minimum, or another distributor to bypass a shortage. Mark the affected release gate and requalify an LCSC alternative. Manufacturer CAD/EDA footprints are starting points only; review against drawings.

## 13. Verification, release gates, and handoff

### 13.1 Acceptance tests

| Test | Method and pass condition |
|---|---|
| Exact-package interface fit | CubeMX/netlist confirms all allocated functions simultaneously, including clocks, analog supplies and DMA; schematic pin numbers independently checked. No electrode/debug sharing. |
| Mechanical fit | 59 × 9 mm target PCB or another outline strictly below 60 × 10 mm; verified connector/land-pattern courtyards, QFN/WSON courtyards, apertures, and battery strain relief. |
| Power/thermal | Sweep cell voltage and exercise worst storage/heater/USB loads. The common 3.3 V rail meets device limits, with no backfeed, proper cutoff, and acceptable local heating. Exercise MCP73871 USB/battery handover and input-current limits; no MCU reset or storage corruption. Check worn and docked states separately. |
| Runtime | All ten production-intent units record ≥16 h of 100 ms clips every 500 ms at 32 kHz/16-bit with fresh 1 Hz sensors and IR reception on the selected battery over the agreed temperature/aging envelope. |
| Recording integrity | Exactly 115,200 scheduled clips of 3,200 samples each (**368,640,000 samples**) over 16 h in the nominal pod clock domain. Verify 500 ms start spacing, 100 ms valid capture windows, microphone settling, and explicit 400 ms gaps. Calibrate clock duration against an independent reference; no silent duplication/loss. Inject storage stalls, correctable/uncorrectable NAND errors, program/erase failures and sensor bus faults; exercise near-full media, verify CRC, bad-block reserves and sample indices. |
| RAM/time deadlines | Link map and stack/high-water evidence meet §8; DMA halves serviced within 32 ms; qualified storage stalls <1 s; capture never blocked by flash or USB work. |
| Power-loss recovery | Cut power during data, metadata, segment rollover and firmware update operations. Recover previous committed records, report any tail loss, and preserve earlier sessions. Demonstrate the power-fail flush arrangement rather than assuming it. |
| Optical/timing | ≥10,000 events per qualified condition, including distance/angle extremes, lighting, thermal/battery extremes, preceding valid/invalid/interfering bursts and simultaneous storage activity. Measure TSOP38238 first-edge delay versus irradiance and AGC history, and verify burst/payload decoding. Compare all headset pairs with independent reference capture. Target ≤500 µs; maximum ≤1 ms for valid EEG-aligned intervals. |
| Timing failure cases | Missed/duplicate frames, bad CRC, false starts, counter wrap, reset, occlusion, dropped Muse packets, and marker ambiguity produce correct flags and bounded/invalid holdover. No false claim of alignment after loss of anchors. |
| EEG integrity | First use a signal source/phantom with 5 kΩ, 50 kΩ and 100 kΩ source impedances and deliberate imbalance. Compare passive harness with powered pod, audio, flash, gas heater and markers individually and together. Meet §6 noise/crosstalk targets before worn testing. |
| Sensor validity | Each 1 Hz value represents a fresh conversion; preserve gas heater validity and light exposure settings. Test saturation, warm-up, disconnection, stale readings and nearby charger heat. |
| Dock services | Correct enumeration/export/resume, file hashes and update recovery; electrode/Muse attachment mechanically excluded. Measure actual export time. |
| Procurement | Every fitted part has an LCSC orderable C-number and enough confirmed supply; resolve microphone lifecycle, battery sourcing and the two-per-pod NAND quantity. |

The current dimensional target, supply inventory, and timing budget have not passed these tests. In particular, ≤1 ms Muse alignment may prove unattainable with the available analog AUX transfer function. A failed timing test requires a documented requirement/architecture review, not a change in how “accuracy” is reported.

### 13.2 Outstanding gates

1. **Athena interface:** confirm contact mapping, references, limits, transfer function, and non-marker channel coupling. No fabricated safe-input limit or unverified pin bridging.
2. **Fleet procurement:** source the STM32L452 and two SPI NAND devices per pod through LCSC; resolve microphone lifecycle and all currently unselected BOM groups including the cell.
3. **Timing chain:** demonstrate hardware marker scheduling, clock-to-audio anchors, optical envelope, and Muse sub-sample fitting against the complete pairwise error budget.
4. **Energy/storage:** replace allocations with measured averages/peaks, prove the cell's usable capacity above cutoff, and qualify SPI NAND ECC/bad-block management, stalls, reserve capacity and power interruption.
5. **Fabrication:** complete exact-package pin review, QFN/WSON placement and stackup, leakage/protection selection, and service-harness interlock.

The next design handoff must include a schematic, verified PCB outline/stackup, exact LCSC BOM with supply snapshot, CubeMX pin/clock report, battery/current worksheet, firmware memory map, marker calibration data, and the acceptance-test report. Until these gates close, label the hardware **engineering prototype**, even though the requirements in this document are fixed.
