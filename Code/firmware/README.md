# Firmware

All sketches build in the Arduino IDE with the **ESP32S3 Dev Module** board. Use the **LoRa** library by Sandeep Mistry. The sketches with a neural network (03, 07) also need **TensorFlowLite_ESP32** by TANAKA Masayuki, v1.0.0.

| Sketch | Runs on | Purpose |
|---|---|---|
| 01_lora_tx | bench node | Sends numbered LoRa packets (SF7, 125 kHz, sync word 0x34) |
| 02_lora_rx_logger | bench node | Logs RSSI, SNR and packet loss to the serial port |
| 03_tflm_benchmark | ground station | Times the INT8 beam selector in TensorFlow Lite Micro (test T6) |
| 03b_mlp_int8_benchmark | ground station | Fallback: the same network written in plain C, with no library |
| 04_drone_lora_tx | drone (ESP32-S3) | Telemetry transmitter used in every outdoor test |
| 05_gs_planb_beams | ground station | Interim 4-beam array |
| 06_phase_state_setter | ground station | Sets one phase state at a time for VNA measurement |
| 07_gs_full_array | ground station | Final 12-beam firmware with sweep, fixed, adaptive and ML modes |

## TensorFlowLite_ESP32 with recent ESP32 cores

With ESP32 core 3.x, v1.0.0 of the library can fail to compile. These are the fixes used in this project, applied to the library folder (`Documents/Arduino/libraries/TensorFlowLite_ESP32/src`).

1. **Error mentioning `count_` in `third_party/flatbuffers/stl_emulation.h`.** In the `span` class, remove `const` from the two private members, so they read `pointer data_;` and `size_type count_;`.
2. **Errors from LCD or camera drivers.** Delete the `src/screen` and `src/bus` folders. The beam selector does not use them.
3. **"operator delete is private" in `micro_error_reporter`.** Create the reporter as a `static` object (`static tflite::MicroErrorReporter error_reporter;`), as sketch 07 does, and never with `new`.

Do not install the Chirale TensorFlowLite library at the same time. Its headers have the same names and the build picks up the wrong ones.
