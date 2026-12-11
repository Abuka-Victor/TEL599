// ===================================================================
// TEL 599  -  Library-free INT8 beam-selector benchmark (test T6, fallback)
// Victor C. Abuka (231398)
//
// Use this ONLY if 03_tflm_benchmark will not compile.
// It runs the SAME quantised weights as the TFLite Micro model, using
// plain C integer arithmetic that follows the TFLite reference kernel.
// No library is needed.
//
// Setup (Arduino IDE)
//   1. mlp_int8.h and mlp_int8_weights.h must be in this sketch folder (they are).
//   2. Board: ESP32S3 Dev Module, same settings as the LoRa sketches.
//   3. Upload, open Serial Monitor at 115200 baud, press RESET on the board.
// ===================================================================

#include "mlp_int8.h"

struct TestCase { int8_t x[24]; int beam; };
static const TestCase kTests[8] = {
  {{49, 47, 39, 39, 27, 39, 33, 44, 33, 39, 39, 39, 49, 49, 39, 39, 49, 39, 49, 49, 49, 39, 39, 39}, 0},
  {{35, 39, 41, 39, 39, 53, 39, 26, 39, 32, 47, 39, 49, 39, 49, 39, 39, 49, 39, 49, 39, 49, 49, 39}, 4},
  {{41, 39, 47, 39, 47, 48, 39, 13, 39, 38, 39, 39, 49, 39, 49, 39, 49, 49, 39, 49, 39, 49, 39, 39}, 5},
  {{23, 39, 41, 39, 39, 47, 52, 46, 26, 39, 39, 39, 49, 39, 49, 39, 39, 49, 49, 49, 49, 39, 39, 39}, 6},
  {{36, 39, 39, 38, 39, 39, 42, 47, 39, 36, 39, 35, 49, 39, 39, 49, 39, 39, 49, 49, 39, 49, 39, 49}, 7},
  {{39, 39, 38, 39, 30, 39, 33, 49, 49, 39, 35, 39, 39, 39, 49, 39, 49, 39, 49, 49, 49, 39, 49, 39}, 8},
  {{46, 41, 39, 19, 39, 39, 37, 39, 43, 39, 39, 47, 49, 49, 39, 49, 39, 39, 49, 39, 49, 39, 39, 49}, 9},
  {{39, 43, 40, 39, 32, 39, 39, 34, 38, 39, 47, 39, 39, 49, 49, 39, 49, 39, 39, 49, 49, 39, 49, 39}, 10},
};

// Weight memory: int8 weights + int32 bias, multiplier and shift per output
static const unsigned kWeightBytes =
    (L1_IN * L1_OUT + L2_IN * L2_OUT + L3_IN * L3_OUT) +
    12 * (L1_OUT + L2_OUT + L3_OUT);

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println(F("\n=== TEL599 T6: library-free INT8 beam-selector benchmark ==="));
  Serial.printf("chip              : %s, %d MHz\n", ESP.getChipModel(), ESP.getCpuFreqMHz());
  Serial.printf("network           : 24 -> 32 -> 16 -> 12, INT8\n");
  Serial.printf("weight memory     : %u bytes\n", kWeightBytes);

  int8_t logits[12];
  int pass = 0;
  for (int t = 0; t < 8; t++) {
    int got = mlp_int8_infer(kTests[t].x, logits);
    Serial.printf("  test %d: expected beam %2d, got %2d  %s\n", t + 1, kTests[t].beam, got,
                  got == kTests[t].beam ? "OK" : "MISMATCH");
    if (got == kTests[t].beam) pass++;
  }
  Serial.printf("self-test         : %d / 8 correct\n", pass);

  volatile int sink = 0;
  sink += mlp_int8_infer(kTests[3].x, logits);         // warm-up
  const int N = 1000;
  uint32_t t0 = micros();
  for (int i = 0; i < N; i++) sink += mlp_int8_infer(kTests[i & 7].x, logits);
  float us = (float)(micros() - t0) / N;

  Serial.printf("\ninference latency : %.1f us (%.3f ms) per decision\n", us, us / 1000.0f);
  Serial.printf("vs 500 ms budget  : %.0f times faster than needed\n", 500000.0f / us);
  Serial.printf("free heap         : %u bytes\n", (unsigned)ESP.getFreeHeap());
  Serial.println(F("\n=== copy everything above and send it to Claude ==="));
}

void loop() { delay(10000); }
