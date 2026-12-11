"""
TEL 599 - Stage 1 beam-selector training pipeline
Victor C. Abuka (231398), University of Ibadan

Builds the beam codebook from the realisable two-bit phase states of a
four-element half-wave-spaced ULA at 915 MHz, generates a synthetic
training set from the array factor, trains an MLP beam selector, and
exports it INT8-quantised for TensorFlow Lite for Microcontrollers.

This is Stage 1 of the two-stage pipeline in Section 3.4.4 of the interim
report: architecture and feature design are validated against simulation
before any measured data exists. Stage 2 fine-tunes on real captures.

Run:  python3 train_beam_selector.py
"""

import numpy as np
import tensorflow as tf
import json, os

rng = np.random.default_rng(231398)
tf.random.set_seed(231398)
OUT = "ml_out"
os.makedirs(OUT, exist_ok=True)

# ===================================================================
# 1. ARRAY MODEL
# ===================================================================
N_EL      = 4                       # elements
D_LAMBDA  = 0.5                     # spacing in wavelengths
N_BITS    = 2                       # phase shifter resolution
PHASES    = np.arange(2**N_BITS) * (2*np.pi / 2**N_BITS)   # 0, 90, 180, 270 deg
THETA     = np.deg2rad(np.linspace(-90, 90, 361))          # 0.5 deg grid, broadside = 0

def array_factor(phase_words, theta=THETA):
    """|AF| in dB for one phase state vector (indices into PHASES)."""
    phi = PHASES[np.asarray(phase_words)]                   # (N_EL,)
    n   = np.arange(N_EL)[:, None]                          # (N_EL,1)
    psi = 2*np.pi*D_LAMBDA*np.sin(theta)[None, :]           # (1,T)
    af  = np.exp(1j*(n*psi + phi[:, None])).sum(axis=0)     # (T,)
    return 20*np.log10(np.abs(af) + 1e-12)

# ---- enumerate every realisable state (element 0 is the phase reference) ----
states = [(0, a, b, c) for a in range(4) for b in range(4) for c in range(4)]
patterns = np.array([array_factor(s) for s in states])      # (64, T)
peaks    = np.rad2deg(THETA[patterns.argmax(axis=1)])
gains    = patterns.max(axis=1)

# ---- greedy codebook selection: distinct peaks, highest gain first ----
MIN_SEP_DEG = 9.0
order = np.argsort(-gains)
cb_idx = []
for i in order:
    if gains[i] < gains.max() - 4.0:          # reject badly degraded patterns
        continue
    if all(abs(peaks[i] - peaks[j]) >= MIN_SEP_DEG for j in cb_idx):
        cb_idx.append(i)
cb_idx = sorted(cb_idx, key=lambda i: peaks[i])
N_BEAMS = len(cb_idx)
CB_STATES   = np.array([states[i] for i in cb_idx])         # (N_BEAMS, 4)
CB_PATTERNS = patterns[cb_idx]                              # (N_BEAMS, T)
CB_PEAKS    = peaks[cb_idx]

print(f"Codebook: {N_BEAMS} beams from {len(states)} realisable states")
print(f"  peak directions (deg): {np.round(CB_PEAKS,1).tolist()}")
print(f"  peak gains      (dBi-rel): {np.round(gains[cb_idx],2).tolist()}")

# ===================================================================
# 2. SYNTHETIC OBSERVATION MODEL
# ===================================================================
# The feature vector is a 12-slot sounding vector: slot b holds the most
# recent RSSI measured while beam b was active, expressed RELATIVE to the
# window mean, plus a validity mask. Referencing to the window mean removes
# path loss -- a 40 dB nuisance variable that would otherwise swamp the
# 12 dB of beam-to-beam variation the decision actually depends on.
HIST          = 6             # soundings per decision window
N_FEAT        = 2*None if False else 0   # set below
CHAIN_LOSS_DB = 6.5           # Section 4.9 estimate; constant, does not move argmax
NOISE_DB      = 2.0           # RSSI measurement spread, dB

THETA_DEG = np.rad2deg(THETA)

def gain_at(beam, theta_deg):
    t = np.argmin(np.abs(THETA_DEG - theta_deg))
    return CB_PATTERNS[beam, t]

GAIN_TABLE = np.array([[gain_at(b, th) for b in range(N_BEAMS)]
                       for th in np.arange(-70, 70.01, 0.25)])   # (n_theta, N_BEAMS)
THETA_GRID = np.arange(-70, 70.01, 0.25)

N_FEAT = 2*N_BEAMS            # relative RSSI per beam + validity mask

def make_set(n):
    X = np.zeros((n, N_FEAT), np.float32)
    y = np.zeros(n, np.int32)
    th = np.zeros(n, np.float32)
    for i in range(n):
        ti    = rng.integers(len(THETA_GRID))
        theta = THETA_GRID[ti]
        pl    = rng.uniform(70, 110)                      # path loss, dB
        tried = rng.choice(N_BEAMS, size=HIST, replace=False)
        rssi  = 14 + GAIN_TABLE[ti, tried] - CHAIN_LOSS_DB - pl + rng.normal(0, NOISE_DB, HIST)
        rel   = (rssi - rssi.mean()) / 10.0               # path-loss invariant, ~unit scale
        X[i, tried]           = rel
        X[i, N_BEAMS + tried] = 1.0
        y[i]  = int(np.argmax(GAIN_TABLE[ti]))
        th[i] = theta
    return X, y, th

Xtr, ytr, _    = make_set(60000)
Xva, yva, _    = make_set(8000)
Xte, yte, thte = make_set(8000)
print(f"Dataset: {Xtr.shape[0]} train / {Xte.shape[0]} test, "
      f"{N_FEAT} features ({HIST} of {N_BEAMS} beams sounded) -> {N_BEAMS} classes")

# ===================================================================
# 3. MODEL
# ===================================================================
model = tf.keras.Sequential([
    tf.keras.layers.Input(shape=(N_FEAT,)),
    tf.keras.layers.Dense(32, activation="relu"),
    tf.keras.layers.Dense(16, activation="relu"),
    tf.keras.layers.Dense(N_BEAMS, activation="softmax"),
])
model.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
              loss="sparse_categorical_crossentropy", metrics=["accuracy"])
model.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=60, batch_size=128, verbose=0)

n_params = model.count_params()
n_macs   = N_FEAT*32 + 32*16 + 16*N_BEAMS
_, acc_f32 = model.evaluate(Xte, yte, verbose=0)
print(f"\nFloat32 model : {n_params} parameters, {n_macs} MACs/inference")
print(f"Float32 top-1 accuracy : {acc_f32*100:.2f}%")

# ---- baselines for context ----
probs = model.predict(Xte, verbose=0)
pred  = probs.argmax(axis=1)
top3  = np.argsort(-probs, axis=1)[:, :3]
acc_top3 = np.mean([t in row for t, row in zip(yte, top3)])

acc_random = 1.0/N_BEAMS
bs_idx     = int(np.argmin(np.abs(CB_PEAKS)))
acc_fixed  = (yte == bs_idx).mean()
# "best sounded": pick the beam with the strongest measurement in the window
sounded    = Xte[:, N_BEAMS:] > 0.5
scores     = np.where(sounded, Xte[:, :N_BEAMS], -9e9)
acc_greedy = (scores.argmax(axis=1) == yte).mean()

# ---- the metric that matters: gain lost AT THE DRONE'S BEARING ----
ti_te   = np.searchsorted(THETA_GRID, thte).clip(0, len(THETA_GRID)-1)
g_best  = GAIN_TABLE[ti_te, yte]
g_pred  = GAIN_TABLE[ti_te, pred]
g_greedy= GAIN_TABLE[ti_te, scores.argmax(axis=1)]
g_fixed = GAIN_TABLE[ti_te, bs_idx]
pen_mlp    = g_best - g_pred
pen_greedy = g_best - g_greedy
pen_fixed  = g_best - g_fixed

print(f"Float32 top-1 : {acc_f32*100:.2f}%   top-3 : {acc_top3*100:.2f}%")
print(f"  baseline - random guess        : {acc_random*100:.2f}%")
print(f"  baseline - fixed broadside     : {acc_fixed*100:.2f}%")
print(f"  baseline - strongest sounded   : {acc_greedy*100:.2f}%")
print(f"\nGain lost at the drone's true bearing vs the oracle beam:")
print(f"  MLP                : mean {pen_mlp.mean():.2f} dB, 90th pct {np.percentile(pen_mlp,90):.2f} dB")
print(f"  strongest sounded  : mean {pen_greedy.mean():.2f} dB, 90th pct {np.percentile(pen_greedy,90):.2f} dB")
print(f"  fixed broadside    : mean {pen_fixed.mean():.2f} dB, 90th pct {np.percentile(pen_fixed,90):.2f} dB")

# ===================================================================
# 4. INT8 QUANTISATION
# ===================================================================
def rep_data():
    for i in range(500):
        yield [Xtr[i:i+1]]

conv = tf.lite.TFLiteConverter.from_keras_model(model)
conv.optimizations = [tf.lite.Optimize.DEFAULT]
conv.representative_dataset = rep_data
conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
conv.inference_input_type  = tf.int8
conv.inference_output_type = tf.int8
# One weight scale per layer (per-tensor). The TensorFlowLite_ESP32 Arduino library
# predates per-channel FULLY_CONNECTED support and would use only the first
# channel's scale, giving wrong outputs (found in test T6).
conv._experimental_disable_per_channel_quantization_for_dense_layers = True
conv._experimental_disable_per_channel = True
tflite_int8 = conv.convert()

conv_f = tf.lite.TFLiteConverter.from_keras_model(model)
tflite_f32 = conv_f.convert()

open(f"{OUT}/beam_selector_int8.tflite", "wb").write(tflite_int8)
print(f"\nFloat32 TFLite : {len(tflite_f32):,} bytes")
print(f"INT8   TFLite : {len(tflite_int8):,} bytes  ({len(tflite_f32)/len(tflite_int8):.2f}x smaller)")

# ---- INT8 accuracy ----
interp = tf.lite.Interpreter(model_content=tflite_int8)
interp.allocate_tensors()
inp, out = interp.get_input_details()[0], interp.get_output_details()[0]
si, zi = inp["quantization"]
correct = 0
for x, t in zip(Xte, yte):
    q = np.clip(np.round(x/si + zi), -128, 127).astype(np.int8)[None, :]
    interp.set_tensor(inp["index"], q)
    interp.invoke()
    if int(interp.get_tensor(out["index"])[0].argmax()) == t:
        correct += 1
acc_int8 = correct/len(yte)
print(f"INT8 top-1 accuracy : {acc_int8*100:.2f}%  (delta {100*(acc_int8-acc_f32):+.2f} pp)")

# ---- arena estimate ----
arena = max(interp._get_tensor_details(i)["shape"].prod()
            for i in range(len(interp.get_tensor_details()))) if False else None
print(f"Tensor arena (measure on target; est. < 4 KB for this topology)")

# ===================================================================
# 5. EXPORT FOR THE ESP32
# ===================================================================
with open(f"{OUT}/beam_selector_model.h", "w") as f:
    f.write("// TEL 599 - INT8 beam selector, generated by train_beam_selector.py\n")
    f.write(f"// {N_FEAT} features -> {N_BEAMS} beams | {len(tflite_int8)} bytes\n")
    f.write("#pragma once\n#include <cstdint>\n\n")
    f.write(f"constexpr int kNumFeatures = {N_FEAT};\n")
    f.write(f"constexpr int kNumBeams    = {N_BEAMS};\n")
    f.write(f"constexpr float kInputScale = {si!r};\nconstexpr int kInputZero = {int(zi)};\n\n")
    f.write("alignas(16) const unsigned char g_beam_model[] = {\n")
    for i in range(0, len(tflite_int8), 12):
        f.write("  " + ", ".join(f"0x{b:02x}" for b in tflite_int8[i:i+12]) + ",\n")
    f.write("};\n")
    f.write(f"const int g_beam_model_len = {len(tflite_int8)};\n\n")
    f.write("// Phase words per beam: {element0, element1, element2, element3}, 0..3 = 0/90/180/270 deg\n")
    f.write(f"const uint8_t g_codebook[{N_BEAMS}][4] = {{\n")
    for s, pk in zip(CB_STATES, CB_PEAKS):
        f.write("  {" + ", ".join(str(int(v)) for v in s) + f"}},  // peak {pk:+.1f} deg\n")
    f.write("};\n")

summary = {
    "codebook_beams": int(N_BEAMS),
    "codebook_peaks_deg": [round(float(p), 1) for p in CB_PEAKS],
    "features": int(N_FEAT),
    "params": int(n_params),
    "macs": int(n_macs),
    "acc_float32": round(float(acc_f32), 4),
    "acc_int8": round(float(acc_int8), 4),
    "acc_random": round(float(acc_random), 4),
    "acc_top3": round(float(acc_top3), 4),
    "acc_strongest_sounded": round(float(acc_greedy), 4),
    "acc_fixed_broadside": round(float(acc_fixed), 4),
    "mean_gain_penalty_db": round(float(pen_mlp.mean()), 3),
    "p90_gain_penalty_db": round(float(np.percentile(pen_mlp,90)), 3),
    "mean_gain_penalty_greedy_db": round(float(pen_greedy.mean()), 3),
    "mean_gain_penalty_fixed_db": round(float(pen_fixed.mean()), 3),
    "soundings_per_decision": int(HIST),
    "tflite_f32_bytes": int(len(tflite_f32)),
    "tflite_int8_bytes": int(len(tflite_int8)),
}
json.dump(summary, open(f"{OUT}/summary.json", "w"), indent=2)
np.save(f"{OUT}/cb_patterns.npy", CB_PATTERNS)
np.save(f"{OUT}/cb_peaks.npy", CB_PEAKS)
np.save(f"{OUT}/theta.npy", np.rad2deg(THETA))
print(f"\nWrote {OUT}/beam_selector_int8.tflite, beam_selector_model.h, summary.json")
