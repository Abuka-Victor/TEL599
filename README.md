# Machine Learning-Optimized Beamforming for Enhanced Drone Communications

**TEL 599 final-year project**, Department of Electrical and Electronic Engineering, University of Ibadan

- **Author:** Victor Chimere Abuka (231398)
- **Supervisor:** Dr Adetoyi

This is a low-cost ground station that strengthens the 915 MHz LoRa telemetry link of a small drone. It does this by steering its receive beam electronically, with no moving parts and no GPS. Four printed dipoles feed four 2-bit switched-line phase shifters, so the array can point one of 12 beams across ±60°. A 4 KB INT8 neural network, running on the ESP32-S3 microcontroller, chooses the beam. It does so after sounding only 6 of the 12 beams.

## How it works

```
DRONE (LiteWing, ESP32-S3)                       GROUND STATION
RFM95W LoRa TX, 915 MHz, SF7, 125 kHz  ~~~~~~>   4 printed dipoles, 164 mm (λ/2) apart
13-byte packet about 5 times a second                 │
                                                  4 × 2-bit phase shifters
                                                  (HMC349 switches + RG316 delay cables:
                                                   0°, 90°, 180°, 270°)
                                                      │
                                                  4-way combiner ──► RFM95W RX ──► ESP32-S3
                                                      ▲                              │
                                                      └──── 8 GPIO lines set the ◄───┘
                                                            beam (INT8 network,
                                                            TensorFlow Lite Micro)
```

The ground station has four modes, selected over USB serial at 115200 baud:

| Command | Mode | What it does |
|---|---|---|
| `s` | Sweep | Steps through all 12 beams, one per packet |
| `b N` | Fixed | Holds beam N (`b 6` points straight ahead) |
| `a` | Adaptive | Sounds all 12 beams, holds the strongest for 20 packets |
| `m` | ML | Sounds 6 beams, the network predicts the best of 12, holds it for 20 packets |

## Main results (outdoor, drone 3.5 m from the array)

| Result | Value |
|---|---|
| Phase-shifter channels (VNA) | 11 of 12 switched states within ±10° of the target phase |
| Interim 4-beam array | Strongest beam was the predicted beam at 7 of 7 bearings; +3.9 dB on average and +7.3 dB at best over a fixed beam |
| 12-beam array | Best beam within one beam of the prediction at 5 of 7 bearings; +1.8 to +7.0 dB over the straight-ahead beam |
| Beam selector, simulated | INT8 network (24-32-16-12, 4,168 bytes): 85.1 % top-1 accuracy, 0.08 dB mean loss |
| Beam selector, on the chip | 364–391 µs per decision; within 0.6 dB (at 0°) and 0.8 dB (at −45°) of the best beam |
| Adaptive mode | Picked the best beam in 28 of 28 decisions |
| Cost | About ₦379,000 per ground station in retail parts |

In free space, the 3.9 dB average gain means about 1.6 times the range from the same drone radio, or the same range with about 60 % less transmit power.

## Repository Code contents

| Folder | Contents |
|---|---|
| `firmware/` | All Arduino sketches, for both the ground station and the drone (see the next table) |
| `ml/simulation/` | First training of the beam selector, using an ideal array model |
| `ml/measured/` | Builds the 12-beam codebook from the VNA measurements and retrains the network; writes `beam_selector_model.h` |
| `tools/gslog.py` | Outdoor test logger: records each run over USB, checks it and repeats it after a USB dropout |
| `tools/analysis/` | Scripts that produce the figures and tables in Chapter 4 of the report |
| `viewer/` | Beam viewer web page: live view over Web Serial in Chrome or Edge, or a replay of the outdoor test |
| `data/` | VNA Touchstone files, outdoor and bench logs, and the result files behind the report's tables |
| `hardware/` | Schematics and PCB design files |
| `docs/` | Final report and the operation and troubleshooting manual |

### Firmware

| Sketch | Runs on | Purpose |
|---|---|---|
| `07_gs_full_array` | **Ground station** | **Final firmware:** 12-beam codebook; sweep, fixed, adaptive and ML modes; reports the cause of each reset |
| `06_phase_state_setter` | Ground station | Service tool: sets any phase state by hand, for checks and VNA measurement |
| `05_gs_planb_beams` | Ground station | Interim 4-beam array |
| `03_tflm_benchmark`, `03b_mlp_int8_benchmark` | Ground station | Inference-time benchmarks of the beam selector |
| `04_drone_lora_tx` | **Drone** | Telemetry transmitter (13-byte packet, CRC-8) used in every test |
| `01_lora_tx`, `02_lora_rx_logger` | Bench boards | Link bring-up: transmitter and logging receiver |

## Quick start

The operation and troubleshooting manual in `docs/` gives the full procedure.

**1. Ground station**
1. Install the Arduino IDE.
2. Install the ESP32 boards package.
3. Install two libraries: **LoRa** by Sandeep Mistry, and **TensorFlowLite_ESP32**. If the TensorFlow library fails to compile, see `firmware/README.md`.
4. Open `firmware/07_gs_full_array/07_gs_full_array.ino`. Keep `beam_selector_model.h` in the same folder.
5. Select **ESP32S3 Dev Module** and upload.
6. Open the Serial Monitor at 115200 baud with line ending "Newline", then type `s`, `b 6`, `a` or `m`.

**2. Drone**
1. Remove the propellers. This firmware replaces the drone's flight firmware.
2. Open `firmware/04_drone_lora_tx/04_drone_lora_tx.ino`.
3. Select **ESP32S3 Dev Module**, with **PSRAM: Disabled** and **USB CDC On Boot: Disabled**.
4. Upload.

**3. Beam viewer:** open `viewer/beam_viewer_12.html` in Chrome or Edge, then click **Connect ground station (USB)**, or **Replay outdoor test** if no hardware is attached.

**4. Logging a test**
```
pip install pyserial
python tools/gslog.py 0 COM6      # sweep, fixed, adaptive and ML runs with the drone at 0°
python tools/gslog.py -45         # the same with the drone at -45°
python tools/gslog.py leak        # direct-pickup check with the combiner output unplugged
```

**5. Rebuilding the codebook and the model**
```
pip install -r requirements.txt
cd ml/measured
python codebook_measured.py      # 12 beams from data/vna/full_array
python train_measured.py         # writes out/beam_selector_model.h
```
Copy the new `beam_selector_model.h` into `firmware/07_gs_full_array/` and upload the sketch again.

## Wiring

| ESP32-S3 (ground station) | Connected to |
|---|---|
| GPIO12 / 13 / 11 / 10 | RFM95W SCK / MISO / MOSI / NSS |
| GPIO9 / GPIO8 | RFM95W RESET / DIO0 |
| GPIO4, 5 | Element 1: A (90°), B (180°) |
| GPIO6, 7 | Element 2: A, B |
| GPIO15, 16 | Element 3: A, B |
| GPIO17, 18 | Element 4: A, B |

| RFM95W (drone) | LiteWing header |
|---|---|
| NSS / SCK / MOSI / MISO | IO15 / IO16 / IO17 / IO18 |
| DIO0 / RESET | IO19 / IO13 |

## Known limitations

- **Flight test not done.** A motor-driver transistor on the drone failed, so all tests were static, at 3.5 m.
- **Shallow outdoor patterns.** The measured beams were shallower than the model predicted, mainly because of ground reflection and coupling between elements.
- **Sounding cost.** At this short range, the packets spent sounding weak beams cost about as much as the better beam gains. The benefit should show at long range or with a moving drone.
- **USB dropouts.** The USB link dropped out during long outdoor runs. The logger recovers from this, and the firmware reports the cause of each reset.

## Licence

Code, firmware and design files are released under the MIT licence (see `LICENSE`). The report, manual and images are © 2026 Victor Chimere Abuka.

## Citation

V. C. Abuka, *Machine Learning-Optimized Beamforming for Enhanced Drone Communications*, B.Sc. final-year project report, Department of Electrical and Electronic Engineering, University of Ibadan, 2026.
