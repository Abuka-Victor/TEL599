// ===================================================================
// TEL 599  -  TFLite Micro beam-selector benchmark on the ESP32-S3   (test T6)
// Victor C. Abuka (231398)
//
// What it does
//   1. Loads the INT8 beam-selector model (4,168 bytes, per-tensor quantised).
//   2. Checks it against 8 test cases whose correct answers are known.
//   3. Runs it 1,000 times and prints the average time per decision.
//   4. Prints the memory used.
//
// Setup (Arduino IDE)
//   1. Tools > Manage Libraries > search "TensorFlowLite_ESP32" > Install.
//   2. beam_selector_model.h must be in this sketch folder (it is).
//   3. Board: ESP32S3 Dev Module, same settings as the LoRa sketches.
//   4. Upload, open Serial Monitor at 115200 baud, press RESET on the board.
//
// The model uses two operators only: FULLY_CONNECTED and SOFTMAX.
// ===================================================================

#include <TensorFlowLite_ESP32.h>
#include "tensorflow/lite/micro/micro_mutable_op_resolver.h"
#include "tensorflow/lite/micro/micro_interpreter.h"
#include "tensorflow/lite/schema/schema_generated.h"
#include "tensorflow/lite/micro/micro_error_reporter.h"

#include "beam_selector_model.h"   // g_beam_model, kNumFeatures, kNumBeams, g_codebook

constexpr int kArenaSize = 8 * 1024;
alignas(16) uint8_t tensor_arena[kArenaSize];

// 8 quantised feature vectors from the simulation test set and the beam the
// model must choose for each (checked against the reference TFLite interpreter).
struct TestCase { int8_t x[24]; int beam; };
static const TestCase kTests[8] = {
  {{39, 39, 45, 39, 36, 42, 31, 42, 39, 39, 39, 39, 39, 39, 49, 49, 49, 49, 49, 49, 39, 39, 39, 39}, 0},
  {{39, 39, 55, 39, 50, 39, 42, 43, 39, -3, 47, 39, 39, 39, 49, 39, 49, 39, 49, 49, 39, 49, 49, 39}, 3},
  {{39, 46, 48, 55, 39, 39, 39, 30, 30, 25, 39, 39, 39, 49, 49, 49, 39, 39, 39, 49, 49, 49, 39, 39}, 4},
  {{39, 45, 39, 39, 50, 39, 39, 21, 42, 43, 32, 39, 39, 49, 39, 39, 49, 39, 39, 49, 49, 49, 49, 39}, 5},
  {{31, 39, 42, 39, 39, 46, 39, 39, 32, 44, 39, 39, 49, 39, 49, 39, 39, 49, 39, 39, 49, 49, 39, 49}, 6},
  {{34, 31, 39, 39, 39, 32, 39, 45, 39, 47, 44, 39, 49, 49, 39, 39, 39, 49, 39, 49, 39, 49, 49, 39}, 8},
  {{39, 39, 39, 16, 39, 45, 39, 39, 49, 39, 39, 47, 39, 39, 39, 49, 49, 49, 49, 39, 49, 39, 39, 49}, 9},
  {{45, 39, 39, 26, 35, 39, 39, 39, 39, 42, 46, 39, 49, 39, 39, 49, 49, 39, 39, 39, 49, 49, 49, 39}, 10},
};

void halt(const char *msg) {
  Serial.println(msg);
  while (true) delay(1000);
}

int argmaxOut(TfLiteTensor *out) {
  int best = 0;
  for (int i = 1; i < kNumBeams; i++)
    if (out->data.int8[i] > out->data.int8[best]) best = i;
  return best;
}

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println(F("\n=== TEL599 T6: TFLite Micro beam-selector benchmark ==="));
  Serial.printf("chip              : %s, %d MHz\n", ESP.getChipModel(), ESP.getCpuFreqMHz());

  const tflite::Model *model = tflite::GetModel(g_beam_model);
  if (model->version() != TFLITE_SCHEMA_VERSION) halt("FATAL: schema version mismatch");

  static tflite::MicroMutableOpResolver<2> resolver;
  resolver.AddFullyConnected();
  resolver.AddSoftmax();

  static tflite::MicroErrorReporter error_reporter;
  static tflite::MicroInterpreter interpreter(model, resolver, tensor_arena, kArenaSize,
                                              &error_reporter, nullptr, nullptr);
  if (interpreter.AllocateTensors() != kTfLiteOk) halt("FATAL: AllocateTensors() failed - raise kArenaSize");

  TfLiteTensor *input  = interpreter.input(0);
  TfLiteTensor *output = interpreter.output(0);

  Serial.printf("model bytes       : %u\n", (unsigned)g_beam_model_len);
  Serial.printf("arena used        : %u of %d bytes\n", (unsigned)interpreter.arena_used_bytes(), kArenaSize);
  Serial.printf("inputs / outputs  : %d / %d\n", input->dims->data[1], output->dims->data[1]);

  // ---- 1. correctness check
  int pass = 0;
  for (int t = 0; t < 8; t++) {
    memcpy(input->data.int8, kTests[t].x, 24);
    interpreter.Invoke();
    int got = argmaxOut(output);
    Serial.printf("  test %d: expected beam %2d, got %2d  %s\n", t + 1, kTests[t].beam, got,
                  got == kTests[t].beam ? "OK" : "MISMATCH");
    if (got == kTests[t].beam) pass++;
  }
  Serial.printf("self-test         : %d / 8 correct\n", pass);

  // ---- 2. timing
  // The interpreter may reuse the input buffer for later layers, so the
  // features are copied in before every call, exactly as the firmware will do.
  const int N = 1000;
  uint32_t t0 = micros();
  for (int i = 0; i < N; i++) {
    memcpy(input->data.int8, kTests[i & 7].x, 24);
    interpreter.Invoke();
  }
  float us = (float)(micros() - t0) / N;

  Serial.printf("\ninference latency : %.1f us (%.3f ms) per decision\n", us, us / 1000.0f);
  Serial.printf("vs 500 ms budget  : %.0f times faster than needed\n", 500000.0f / us);
  Serial.printf("free heap         : %u bytes\n", (unsigned)ESP.getFreeHeap());

  memcpy(input->data.int8, kTests[3].x, 24);
  interpreter.Invoke();
  int best = argmaxOut(output);
  Serial.printf("\nexample decision  : beam %d -> phase words %d %d %d %d\n", best,
                g_codebook[best][0], g_codebook[best][1], g_codebook[best][2], g_codebook[best][3]);
  Serial.println(F("\n=== copy everything above and send it to Claude ==="));
}

void loop() { delay(10000); }
