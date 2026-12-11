// ===================================================================
// TEL 599  -  Full-array ground station: 12-beam codebook + ML beam selector
// Victor C. Abuka (231398)
//
// Hardware
//   LoRa module (combiner SUM -> ANT): SCK 12, MISO 13, MOSI 11, NSS 10, RST 9, DIO0 8
//   Phase-shifter lanes (each GPIO drives CTRL of both switches of one stage):
//     Element 1: A = GPIO4   B = GPIO5
//     Element 2: A = GPIO6   B = GPIO7
//     Element 3: A = GPIO15  B = GPIO16
//     Element 4: A = GPIO17  B = GPIO18
//     A stage = 90 deg (238 mm delay), B stage = 180 deg (291 mm delay)
//   All switches: VDD -> 3V3, GND -> GND, EN -> GND
//
// Beams 0..11 come from g_codebook in beam_selector_model.h (built from the
// measured VNA data of all four lanes). Beam 6 points at broadside (about 0 deg).
//
// Commands (Serial Monitor, line ending "Newline")
//   s        sweep: next beam after every packet (default)
//   b N      fixed beam N (0..11), e.g.  b 6
//   a        adaptive: try all 12 beams, keep the strongest for 20 packets
//   m        ML: try 6 beams, the network picks the best of 12, hold 20 packets
//
// Output, one line per packet:   t_ms,seq,mode,beam,rssi,snr,crc_ok
// plus "#ADAPT ..." / "#ML ..." decision lines and a "#BEAMS" summary every 5 s.
//
// Build: board "ESP32S3 Dev Module", libraries LoRa (Sandeep Mistry) and
// TensorFlowLite_ESP32 (same as the T6 benchmark sketch).
// ===================================================================

#include <SPI.h>
#include <LoRa.h>
#include <math.h>
#include <esp_system.h>
#include <TensorFlowLite_ESP32.h>
#include "tensorflow/lite/micro/micro_error_reporter.h"
#define TFLM_OLD_API 1
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/schema/schema_generated.h"
#include "beam_selector_model.h"   // g_beam_model, kNumFeatures, kNumBeams, g_codebook

#define PIN_SCK   12
#define PIN_MISO  13
#define PIN_MOSI  11
#define PIN_CS    10
#define PIN_RST    9
#define PIN_DIO0   8

const int PIN_A[4] = {4, 6, 15, 17};
const int PIN_B[4] = {5, 7, 16, 18};

#define LORA_FREQ   915E6
#define LORA_SF     7
#define LORA_BW     125E3
#define LORA_CR     5
#define LORA_SYNC   0x34
#define NODE_ID     0xA7

#define STATS_MS      5000
#define TIMEOUT_MS     450   // no packet for this long -> count as lost, move on
#define HOLD_PACKETS    20   // adaptive / ML: packets to keep the chosen beam
#define ML_SOUND         6   // beams sounded per ML decision

enum Mode { SWEEP, FIXED, ADAPT, ML };
Mode mode = SWEEP;
int beam = 0;

// adaptive / ML state
int   step = 0;              // index into the sounding list
int   holdLeft = 0;
bool  holding = false;
int   soundList[kNumBeams];
int   nSound = 0;
float soundRssi[kNumBeams];
int   mlPhase = 0;           // alternates the even and odd beam sets

// statistics
uint32_t nRx[kNumBeams], nLost[kNumBeams];
float    rssiSum[kNumBeams];
uint32_t tStats = 0, tLast = 0;
int32_t  lastSeq = -1;

// TFLM
constexpr int kArenaSize = 16 * 1024;
alignas(16) uint8_t tensor_arena[kArenaSize];
tflite::MicroInterpreter *interp = nullptr;
TfLiteTensor *mlIn = nullptr, *mlOut = nullptr;

uint8_t crc8(const uint8_t *d, size_t n) {
  uint8_t c = 0x00;
  for (size_t i = 0; i < n; i++) {
    c ^= d[i];
    for (uint8_t b = 0; b < 8; b++) c = (c & 0x80) ? (uint8_t)((c << 1) ^ 0x07) : (uint8_t)(c << 1);
  }
  return c;
}

void setBeam(int b) {
  beam = ((b % kNumBeams) + kNumBeams) % kNumBeams;
  for (int e = 0; e < 4; e++) {
    uint8_t w = g_codebook[beam][e];          // 0 = 00, 1 = 10, 2 = 01, 3 = 11
    digitalWrite(PIN_A[e], (w & 1) ? HIGH : LOW);
    digitalWrite(PIN_B[e], (w & 2) ? HIGH : LOW);
  }
}

const char *modeName() {
  return mode == SWEEP ? "sweep" : mode == FIXED ? "fixed" : mode == ADAPT ? "adapt" : "ml";
}

void resetStats() {
  for (int i = 0; i < kNumBeams; i++) { nRx[i] = 0; nLost[i] = 0; rssiSum[i] = 0; }
  tStats = millis();
}

void startSounding() {
  holding = false; step = 0;
  if (mode == ADAPT) {
    nSound = kNumBeams;
    for (int i = 0; i < kNumBeams; i++) soundList[i] = i;
  } else {                                     // ML: even beams, then odd beams next time
    nSound = ML_SOUND;
    for (int i = 0; i < ML_SOUND; i++) soundList[i] = 2 * i + mlPhase;
    mlPhase ^= 1;
  }
  setBeam(soundList[0]);
}

int mlDecide(uint32_t *us) {
  // features: relative RSSI per sounded beam (/10 dB) + validity mask, as in training
  float sum = 0; int n = 0;
  for (int i = 0; i < nSound; i++) if (soundRssi[i] > -199) { sum += soundRssi[i]; n++; }
  if (n < 2) return -1;
  float mean = sum / n;
  float feat[kNumFeatures];
  for (int i = 0; i < kNumFeatures; i++) feat[i] = 0;
  for (int i = 0; i < nSound; i++) {
    if (soundRssi[i] <= -199) continue;
    feat[soundList[i]] = (soundRssi[i] - mean) / 10.0f;
    feat[kNumBeams + soundList[i]] = 1.0f;
  }
  for (int i = 0; i < kNumFeatures; i++) {
    int q = (int)lroundf(feat[i] / kInputScale) + kInputZero;
    mlIn->data.int8[i] = (int8_t)(q < -128 ? -128 : (q > 127 ? 127 : q));
  }
  uint32_t t0 = micros();
  if (interp->Invoke() != kTfLiteOk) return -1;
  *us = micros() - t0;
  int best = 0;
  for (int i = 1; i < kNumBeams; i++) if (mlOut->data.int8[i] > mlOut->data.int8[best]) best = i;
  return best;
}

// called after every received packet (rssi valid) or after a timeout (rssi = NAN)
void nextBeam(float rssi) {
  if (mode == SWEEP) { setBeam(beam + 1); return; }
  if (mode == FIXED) return;
  if (holding) {
    if (--holdLeft <= 0) startSounding();
    return;
  }
  soundRssi[step] = isnan(rssi) ? -200 : rssi;
  step++;
  if (step < nSound) { setBeam(soundList[step]); return; }

  int best = -1;
  if (mode == ADAPT) {
    best = 0;
    for (int i = 1; i < nSound; i++) if (soundRssi[i] > soundRssi[best]) best = i;
    best = soundList[best];
    Serial.print(F("#ADAPT sounded"));
    for (int i = 0; i < nSound; i++) Serial.printf(" %.0f", soundRssi[i]);
    Serial.printf(" -> beam %d\n", best);
  } else {
    uint32_t us = 0;
    best = mlDecide(&us);
    Serial.print(F("#ML sounded"));
    for (int i = 0; i < nSound; i++) Serial.printf(" b%d:%.0f", soundList[i], soundRssi[i]);
    if (best < 0) { Serial.println(F(" -> too few packets, sounding again")); startSounding(); return; }
    Serial.printf(" -> beam %d (%lu us)\n", best, (unsigned long)us);
  }
  setBeam(best);
  holding = true;
  holdLeft = HOLD_PACKETS;
}

esp_reset_reason_t bootReason;

const char *resetName(esp_reset_reason_t r) {
  switch (r) {
    case ESP_RST_POWERON:  return "POWER-ON";
    case ESP_RST_EXT:      return "EXTERNAL PIN";
    case ESP_RST_SW:       return "SOFTWARE";
    case ESP_RST_PANIC:    return "CRASH (PANIC)";
    case ESP_RST_INT_WDT:  return "INTERRUPT WATCHDOG";
    case ESP_RST_TASK_WDT: return "TASK WATCHDOG";
    case ESP_RST_WDT:      return "OTHER WATCHDOG";
    case ESP_RST_BROWNOUT: return "BROWNOUT (supply voltage dipped)";
    default:               return "OTHER";
  }
}

void handleSerial() {
  if (!Serial.available()) return;
  String s = Serial.readStringUntil('\n');
  s.trim();
  if (s.length() == 0) return;
  if (s == "s") { mode = SWEEP; Serial.println(F("# mode: sweep")); }
  else if (s == "a") { mode = ADAPT; startSounding(); Serial.println(F("# mode: adaptive (12 beams)")); }
  else if (s == "m") { mode = ML; startSounding(); Serial.println(F("# mode: ML (6 sounded)")); }
  else if (s.startsWith("b ")) {
    int b = s.substring(2).toInt();
    if (b < 0 || b >= kNumBeams) { Serial.println(F("! beam must be 0-11")); return; }
    mode = FIXED; setBeam(b); Serial.printf("# mode: fixed beam %d\n", beam);
  } else { Serial.println(F("! commands: s | b N | a | m")); return; }
  Serial.printf("# up %lu ms, last reset: %s\n", (unsigned long)millis(), resetName(bootReason));
  resetStats();
}

void setup() {
  Serial.begin(115200);
  Serial.setTimeout(50);
  for (int e = 0; e < 4; e++) { pinMode(PIN_A[e], OUTPUT); pinMode(PIN_B[e], OUTPUT); }
  setBeam(0);
  delay(1500);

  const tflite::Model *model = tflite::GetModel(g_beam_model);
  static tflite::MicroMutableOpResolver<2> resolver;
  resolver.AddFullyConnected();
  resolver.AddSoftmax();
#if TFLM_OLD_API
  static tflite::MicroErrorReporter error_reporter;
  static tflite::MicroInterpreter interpreter(model, resolver, tensor_arena, kArenaSize,
                                              &error_reporter, nullptr, nullptr);
#else
  static tflite::MicroInterpreter interpreter(model, resolver, tensor_arena, kArenaSize);
#endif
  if (interpreter.AllocateTensors() != kTfLiteOk) {
    Serial.println(F("# FATAL: model setup failed"));
    while (true) delay(1000);
  }
  interp = &interpreter;
  mlIn = interpreter.input(0);
  mlOut = interpreter.output(0);

  SPI.begin(PIN_SCK, PIN_MISO, PIN_MOSI, PIN_CS);
  LoRa.setPins(PIN_CS, PIN_RST, PIN_DIO0);
  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println(F("# FATAL: LoRa.begin() failed"));
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW);
  LoRa.setCodingRate4(LORA_CR);
  LoRa.setSyncWord(LORA_SYNC);
  LoRa.enableCrc();
  LoRa.receive();

  Serial.println(F("# TEL599 full-array ground station (12 beams, ML selector)"));
  bootReason = esp_reset_reason();
  Serial.printf("# reset reason: %s (%d)\n", resetName(bootReason), (int)bootReason);
  Serial.printf("# model %d bytes, arena used %u bytes\n", g_beam_model_len, (unsigned)interpreter.arena_used_bytes());
  Serial.println(F("# commands: s = sweep, b N = fixed beam N, a = adaptive, m = ML"));
  Serial.println(F("t_ms,seq,mode,beam,rssi,snr,crc_ok"));
  resetStats();
  tLast = millis();
}

void loop() {
  handleSerial();

  int sz = LoRa.parsePacket();
  if (sz == 13) {
    uint8_t p[13];
    for (int i = 0; i < 13; i++) p[i] = LoRa.read();
    if (p[0] == NODE_ID) {
      bool ok = (crc8(p, 12) == p[12]);
      uint16_t seq = ((uint16_t)p[1] << 8) | p[2];
      int   rssi = LoRa.packetRssi();
      float snr  = LoRa.packetSnr();
      int   usedBeam = beam;

      if (lastSeq >= 0) {
        int gap = (int)(uint16_t)(seq - (uint16_t)lastSeq) - 1;
        if (gap > 0 && gap < 50) nLost[usedBeam] += gap;
      }
      lastSeq = seq;

      Serial.printf("%lu,%u,%s,%d,%d,%.2f,%d\n", (unsigned long)millis(), seq, modeName(),
                    usedBeam, rssi, snr, ok ? 1 : 0);
      if (ok) { nRx[usedBeam]++; rssiSum[usedBeam] += rssi; }
      tLast = millis();
      nextBeam(ok ? (float)rssi : NAN);
    }
  } else if (millis() - tLast > TIMEOUT_MS) {      // nothing heard on this beam
    tLast = millis();
    if (mode != FIXED) nextBeam(NAN);
  }

  if (millis() - tStats >= STATS_MS) {
    Serial.print(F("#BEAMS mode=")); Serial.print(modeName());
    for (int i = 0; i < kNumBeams; i++) {
      Serial.printf(" | b%d rx=%lu rssi=", i, (unsigned long)nRx[i]);
      if (nRx[i]) Serial.print(rssiSum[i] / nRx[i], 1); else Serial.print(F("-"));
    }
    Serial.println();
    resetStats();
  }
}
