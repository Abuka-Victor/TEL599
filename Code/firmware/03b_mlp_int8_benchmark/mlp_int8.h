// TEL 599 - plain-C INT8 multilayer perceptron (24 -> 32 -> 16 -> 12)
// Integer arithmetic follows the TensorFlow Lite reference kernel for a
// per-channel quantised FULLY_CONNECTED layer.
#pragma once
#include <stdint.h>
#include "mlp_int8_weights.h"

static inline int32_t srdhm(int32_t a, int32_t b) {            // SaturatingRoundingDoublingHighMul
  if (a == b && a == INT32_MIN) return INT32_MAX;
  int64_t ab = (int64_t)a * (int64_t)b;
  int32_t nudge = ab >= 0 ? (1 << 30) : (1 - (1 << 30));
  return (int32_t)((ab + nudge) / (1ll << 31));
}
static inline int32_t rdbpot(int32_t x, int e) {                // RoundingDivideByPOT
  if (e <= 0) return x;
  int32_t mask = (int32_t)((1ll << e) - 1), rem = x & mask, th = (mask >> 1) + (x < 0 ? 1 : 0);
  return (x >> e) + (rem > th ? 1 : 0);
}
static inline int32_t mbqm(int32_t x, int32_t m, int s) {       // MultiplyByQuantizedMultiplier
  int ls = s > 0 ? s : 0, rs = s > 0 ? 0 : -s;
  return rdbpot(srdhm(x * (1 << ls), m), rs);
}
static void fc(const int8_t *x, int nin, int8_t *y, int nout, const int8_t *w, const int32_t *b,
               const int32_t *mult, const int32_t *sh, int32_t zin, int32_t zout, int relu) {
  for (int o = 0; o < nout; o++) {
    int32_t acc = b[o];
    const int8_t *wr = w + o * nin;
    for (int i = 0; i < nin; i++) acc += ((int32_t)x[i] - zin) * (int32_t)wr[i];
    int32_t v = mbqm(acc, mult[o], sh[o]) + zout;
    int32_t lo = relu ? zout : -128;                            // ReLU folded into the clamp
    if (v < lo) v = lo;
    if (v > 127) v = 127;
    y[o] = (int8_t)v;
  }
}
// x: 24 quantised features; logits: 12 quantised outputs; returns the selected beam
static int mlp_int8_infer(const int8_t *x, int8_t *logits) {
  int8_t h1[L1_OUT], h2[L2_OUT];
  fc(x,  L1_IN, h1, L1_OUT, l1_w, l1_b, l1_mult, l1_shift, l1_in_zero, l1_out_zero, 1);
  fc(h1, L2_IN, h2, L2_OUT, l2_w, l2_b, l2_mult, l2_shift, l2_in_zero, l2_out_zero, 1);
  fc(h2, L3_IN, logits, L3_OUT, l3_w, l3_b, l3_mult, l3_shift, l3_in_zero, l3_out_zero, 0);
  int best = 0;
  for (int i = 1; i < L3_OUT; i++) if (logits[i] > logits[best]) best = i;
  return best;
}
