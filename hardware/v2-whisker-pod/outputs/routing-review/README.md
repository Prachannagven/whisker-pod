# V2 PCB routing review

Completed 2026-10-02 with KiCad 10.0.4.

Board: [v2-whisker-pod.kicad_pcb](../../v2-whisker-pod/v2-whisker-pod.kicad_pcb).
Preview: [pcb-top.png](pcb-top.png).

| Item | Result |
| --- | --- |
| Board outline | 32 × 26.5 mm, excluding the projecting USB plug |
| Component placement | 61 footprints, all on the front |
| Copper layers | F.Cu signals/components; In1.Cu ground; In2.Cu signals; B.Cu signals/ground fill |
| Track widths | 0.10–0.40 mm; power tracks widened where clearance permits |
| Routing vias | 106, all 0.45 mm diameter / 0.20 mm drill, through vias |
| Ground | Filled internal plane, front/back pours, stitching vias |
| DRC | 0 violations |
| Unconnected items | 0 |
| Schematic parity | 0 issues |

The DRC results are in [drc.json](drc.json). Checks include refilling the zones and comparing the board with the schematic. Via dimensions refer to routing vias; connector and test-point holes retain their footprint drill sizes. No components were moved to the back.

The approved schematic corrections are included:

- R13 is 22 Ω, Yageo RC0100FR-0722RL, LCSC C850018.
- U6 DAT3/CS connects to STM32 PB11, pin 22, on SPI1_MEM_CS. The symbol's PB11 electrical type was corrected to bidirectional.
- Y1 connects to PC14/PC15. C24/C25 are 4.7 pF, Samsung CL03C4R7CA3GNNC, LCSC C307407, 0201.

Corrected board-specific footprints are in the project-local `routing.pretty` library, with matching schematic assignments. Changes include microphone acoustic-hole plating, USB pad annular rings, crowded silkscreen, and test-point courtyards. The project library table includes these footprints. Board 3D model references use project-relative paths.

Routing is complete, but this is not a fabrication release. The following checks remain outside the routing validation:

- The existing schematic ERC has 19 errors (15 unused pins without no-connect markers and four undriven power-input reports) and 351 warnings (295 off-grid endpoints and 56 pin-type conflicts). See [erc.json](erc.json). A clean PCB DRC does not clear these schematic reports.
- Confirm the USB connector ordering code and mechanical drawing: U2's LCSC field is C3148220, its datasheet field refers to C3148223, and the USB connector PDF in `references` describes a different connector. Check board thickness and docking fit against the actual ordered plug.
- The board retains the 1.6 mm thickness setting. Finalize the four-layer dielectric stackup with the fabricator. USB differential impedance has not been field-solver verified; the DRC result does not establish a 90 Ω differential impedance.
- Verify oscillator startup/frequency on the prototype. The 4.7 pF LSE capacitors assume approximately 1.65 pF effective stray capacitance for the crystal's 4 pF load specification; that stray capacitance is an estimate.

To rerun the PCB check from the repository root:

```sh
kicad-cli pcb drc --refill-zones --schematic-parity --format json \
  -o /tmp/whisker-v2-drc.json \
  hardware/v2-whisker-pod/v2-whisker-pod/v2-whisker-pod.kicad_pcb
```

[Front copper](front-copper.svg) and [internal ground plane](ground-plane.svg) are supplied for layout review. No fabrication order or commit was made.
