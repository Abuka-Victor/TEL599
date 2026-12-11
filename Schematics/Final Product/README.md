# FYP_Project_Board: ML-Optimised Beamforming Ground Station (915 MHz)

This is the KiCad 10 project for the TEL 599 final-year project, *ML-Optimized Beamforming for Drone Communications*. It turns the bench prototype into one fabrication-ready 4-layer PCB. The board contains:

* 4 × 2-bit phase-shifter channels: 0 / 90 / 180 / 270°, four HMC349ALP4CE SPDT switches per channel, and printed microstrip delay lines.
* A 3 × Wilkinson 4:1 printed combiner. Its output goes either to the on-board RFM95W LoRa receiver or to an SMA test port.
* An ESP32-S3-WROOM-1 controller that runs the beam-selection firmware.
* USB-C 5 V power with ESD protection, a polyfuse and a 3.3 V LDO.

| | |
|---|---|
| Board | 160 × 98 mm, 4 layers, 1.6 mm, 2 mm corner radius, 4 × M3 mounting holes |
| Checks | ERC: 0 errors, 0 warnings. DRC: 0 violations, 0 unconnected, schematic/PCB parity clean (`docs/ERC_report.rpt`, `docs/DRC_report.rpt`) |
| Parts | 115 placed parts (DNP excluded) |

## Project layout

| Path | Contents |
|---|---|
| `FYP_Project_Board.kicad_pro / .kicad_sch / .kicad_pcb / .kicad_dru` | Project, root schematic, board, custom design rules |
| `power_usb, mcu, combiner_lora, channel1..4 .kicad_sch` | Hierarchical sheets |
| `lib/FYP_Board.kicad_sym`, `lib/FYP_Board.pretty/` | Project libraries: HMC349ALP4CE symbol, Wilkinson symbol and printed-Wilkinson net-tie footprint. Referenced through the project `sym-lib-table` / `fp-lib-table` (`${KIPRJMOD}`), so the project is self-contained. |
| `fab/FYP_Project_Board_gerbers_drill.zip` | **Upload this to the board house.** Gerbers (RS-274X X2, all 11 layers), Excellon drill (PTH + NPTH, mm), drill maps, job file, IPC-D-356 netlist |
| `fab/assembly/` | `*_BOM_JLCPCB.csv` (Comment / Designator / Footprint / LCSC), `*_CPL_JLCPCB.csv` (placement), full BOM including DNP parts, top assembly drawing |
| `docs/` | Schematic PDF, per-layer PCB PDF, STEP model and 3D renders, ERC/DRC reports |
| `tools/generator/` | The Python scripts that generated the schematic, footprint and layout. Kept for reference only; edit the design in KiCad. |

## Fabrication notes (copy into the order notes)

1. **Stackup**: JLCPCB **JLC04161H-7628** (4 layer, 1.6 mm), with 1 oz outer and 0.5 oz inner copper. The stackup is stored in the board file (Board Setup → Physical Stackup).

   | Layer | Use |
   |---|---|
   | L1 (F.Cu) | RF microstrip and all components |
   | L2 (In1.Cu) | Solid GND, the RF reference plane |
   | L3 (In2.Cu) | +5V plane (RF side) and +3V3 plane (controller side) |
   | L4 (B.Cu) | Control and SPI routing, plus GND pour |

2. **Impedance control: required.** The L1 lines are referenced to L2 (prepreg h = 0.2104 mm, εr ≈ 4.4).
   * 50 Ω lines are **0.36 mm** wide.
   * The 70.7 Ω Wilkinson arms are **0.18 mm** wide.
   * Order "impedance control: yes", using the JLC04161H-7628 stackup.
3. Surface finish **ENIG** (QFN thermal pads, edge-launch SMAs). Green mask, white silk.
4. Vias:
   * 0.3 mm drill / 0.6 mm pad, tented.
   * ESP32 module footprint thermal vias: 0.2 mm.
   * Min track / gap: 0.18 mm / 0.15 mm (design clearance is 0.2 mm; 0.15 mm is allowed only between power nets).
5. Edge-mount parts:
   * The five SMA connectors (J1–J5) are edge-launch.
   * The ESP32-S3 antenna overhangs the top edge on purpose, so there is no copper under it.
   * The USB-C receptacle sits on the right edge.
   * The DRC rule file waives only these edge/silk checks for these parts.
6. Assembly:
   * `BOM_JLCPCB.csv` + `CPL_JLCPCB.csv` are ready for SMT assembly.
   * **Check the part rotations in the JLC preview**, especially for QFN, SOT-23-5/6, SOT-223 and the USB-C connector, because library rotation conventions differ.
   * Parts without an LCSC number in the BOM must be **sourced or consigned**: HMC349ALP4CE (×16), SN74AHCT1G04 (×8), RFM95W-915S2, the SMA connectors, the MF-NSMF110 fuse and the UART header. Alternatively, hand-solder them.
   * **Verify every LCSC number and its stock before ordering.**

## Design notes for whoever builds or extends this

* **Phase-shifter channel (per element):** two cascaded 1-bit stages (A = 90°, B = 180°). Each stage is an SPDT pair (S1/S2) that switches between a reference path and a delay path. The delay lines are exactly λg/4 = 45.0 mm (A) and λg/2 = 90.0 mm (B) longer than the reference path, after a −2 % correction for the solder mask.
* **Change from the prototype:** each stage's second switch is driven through a 74AHCT1G04 inverter (U*n*5, U*n*6), so a single GPIO selects both switches. The **firmware GPIO map is unchanged**: logic 1 on A/B inserts the 90°/180° delay.

  | Signal | ESP32-S3 GPIO |
  |---|---|
  | PH1_A / PH1_B | IO4 / IO5 |
  | PH2_A / PH2_B | IO6 / IO7 |
  | PH3_A / PH3_B | IO15 / IO16 |
  | PH4_A / PH4_B | IO17 / IO18 |
  | LoRa NSS / SCK / MOSI / MISO | IO10 / IO12 / IO11 / IO13 |
  | LoRa RST / DIO0 / DIO1 | IO9 / IO8 / IO14 |
  | Status LED | IO21 |
  | UART0 debug | TX0/RX0 on J7 |

* **USB:** native USB on IO19/IO20. In the Arduino IDE / PlatformIO, enable **"USB CDC On Boot"** so serial logging works over USB-C. BOOT (SW2) and RESET (SW1) are for manual download mode.
* **Combiner output select (0 Ω links):**
  * R4 fitted, R5 open (default): combined RF goes to the RFM95W.
  * R5 fitted, R4 open: combined RF goes to the RF TEST SMA (J5), for VNA / spectrum-analyser measurement.
  * C1 is an optional (DNP) shunt matching position.
* **Calibration:** the printed delay lines and switch insertion phase differ from the hand-built prototype, so **re-measure the 4-bit-per-element codebook** before reusing the trained model's phase table. Use J5 with R5 fitted, a VNA, and step through each element's 4 states.
* **Power:** USB-C 5 V → 1.1 A polyfuse → +5 V (RF switches and inverters) → AMS1117-3.3 → +3V3 (ESP32, RFM95W). CC1/CC2 have 5.1 kΩ pull-downs, so the board draws default USB power. VBUS is routed at 0.25 mm near the receptacle, which is fine for this board's < 0.5 A draw.

## Regenerating outputs

Open `FYP_Project_Board.kicad_pro` in KiCad 10. Then either use *Fabrication Outputs* in the PCB editor, or run `kicad-cli`, for example:

```bash
kicad-cli pcb drc --refill-zones --schematic-parity FYP_Project_Board.kicad_pcb
```
