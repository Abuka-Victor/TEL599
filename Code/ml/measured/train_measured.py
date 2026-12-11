"""TEL 599 - retrain the INT8 beam selector on the MEASURED 12-beam codebook.
Same network, features and quantisation as Appendix F; only the beam patterns change:
they are computed from the VNA-measured lane weights (codebook_measured.py) instead of
ideal phase shifts, and nulls are floored 15 dB below the peak, as the outdoor test showed
that real nulls are much shallower than the model predicts."""
import numpy as np, tensorflow as tf, json
rng = np.random.default_rng(231398); tf.random.set_seed(231398)
CB = json.load(open('out/codebook.json'))
PAT = np.load('out/cb_patterns.npy'); TH = np.load('out/theta.npy')
NB = PAT.shape[0]; HIST = 6; NOISE_DB = 2.0; FLOOR_DB = 15.0
PATF = np.maximum(PAT, PAT.max() - FLOOR_DB)
THG = np.arange(-70, 70.01, 0.25)
GT = np.array([PATF[:, int(np.argmin(np.abs(TH - t)))] for t in THG])     # (n_theta, NB)
NF = 2 * NB
def make_set(n):
    X = np.zeros((n, NF), np.float32); y = np.zeros(n, np.int32); th = np.zeros(n, np.float32)
    for i in range(n):
        ti = rng.integers(len(THG)); pl = rng.uniform(70, 110)
        tried = rng.choice(NB, size=HIST, replace=False)
        rssi = 14 + GT[ti, tried] - pl + rng.normal(0, NOISE_DB, HIST)
        X[i, tried] = (rssi - rssi.mean()) / 10.0; X[i, NB + tried] = 1.0
        y[i] = int(GT[ti].argmax()); th[i] = THG[ti]
    return X, y, th
Xtr, ytr, _ = make_set(60000); Xva, yva, _ = make_set(8000); Xte, yte, thte = make_set(8000)
model = tf.keras.Sequential([tf.keras.layers.Input(shape=(NF,)),
    tf.keras.layers.Dense(32, activation='relu'), tf.keras.layers.Dense(16, activation='relu'),
    tf.keras.layers.Dense(NB, activation='softmax')])
model.compile(optimizer=tf.keras.optimizers.Adam(1e-3), loss='sparse_categorical_crossentropy', metrics=['accuracy'])
model.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=60, batch_size=128, verbose=0)
_, acc_f32 = model.evaluate(Xte, yte, verbose=0)
pred = model.predict(Xte, verbose=0).argmax(1)
ti_te = np.searchsorted(THG, thte).clip(0, len(THG) - 1)
sounded = Xte[:, NB:] > 0.5; greedy = np.where(sounded, Xte[:, :NB], -9e9).argmax(1)
BS = CB['broadside_beam']
pen = lambda p: GT[ti_te, yte] - GT[ti_te, p]
def rep():
    for i in range(500): yield [Xtr[i:i + 1]]
cv = tf.lite.TFLiteConverter.from_keras_model(model)
cv.optimizations = [tf.lite.Optimize.DEFAULT]; cv.representative_dataset = rep
cv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
cv.inference_input_type = tf.int8; cv.inference_output_type = tf.int8
cv._experimental_disable_per_channel_quantization_for_dense_layers = True
cv._experimental_disable_per_channel = True
tfl = cv.convert(); open('out/beam_selector_int8.tflite', 'wb').write(tfl)
it = tf.lite.Interpreter(model_content=tfl); it.allocate_tensors()
inp, out = it.get_input_details()[0], it.get_output_details()[0]; si, zi = inp['quantization']
q_pred = []
for x in Xte:
    it.set_tensor(inp['index'], np.clip(np.round(x / si + zi), -128, 127).astype(np.int8)[None, :]); it.invoke()
    q_pred.append(int(it.get_tensor(out['index'])[0].argmax()))
q_pred = np.array(q_pred)
S = {'acc_float32': round(float(acc_f32), 4), 'acc_int8': round(float((q_pred == yte).mean()), 4),
     'acc_strongest_sounded': round(float((greedy == yte).mean()), 4), 'acc_fixed_broadside': round(float((yte == BS).mean()), 4),
     'mean_penalty_int8_db': round(float(pen(q_pred).mean()), 2), 'p90_penalty_int8_db': round(float(np.percentile(pen(q_pred), 90)), 2),
     'mean_penalty_greedy_db': round(float(pen(greedy).mean()), 2), 'mean_penalty_fixed_db': round(float(pen(np.full_like(yte, BS)).mean()), 2),
     'tflite_int8_bytes': len(tfl), 'input_scale': float(si), 'input_zero': int(zi)}
print(json.dumps(S, indent=1)); json.dump(S, open('out/train_summary.json', 'w'), indent=1)
with open('out/beam_selector_model.h', 'w') as f:
    f.write('// TEL 599 - INT8 beam selector retrained on the MEASURED full-array codebook (train_measured.py)\n')
    f.write(f'// {NF} features -> {NB} beams | {len(tfl)} bytes | per-tensor quantisation\n#pragma once\n#include <cstdint>\n\n')
    f.write(f'constexpr int kNumFeatures = {NF};\nconstexpr int kNumBeams    = {NB};\n')
    f.write(f'constexpr float kInputScale = {si!r};\nconstexpr int kInputZero = {int(zi)};\n\n')
    f.write('alignas(16) const unsigned char g_beam_model[] = {\n')
    for i in range(0, len(tfl), 12): f.write('  ' + ', '.join(f'0x{b:02x}' for b in tfl[i:i + 12]) + ',\n')
    f.write(f'}};\nconst int g_beam_model_len = {len(tfl)};\n\n')
    f.write('// Phase word per element {E1, E2, E3, E4}: 0 = 00 (0 deg), 1 = 10 (90), 2 = 01 (180), 3 = 11 (270)\n')
    f.write(f'const uint8_t g_codebook[{NB}][4] = {{\n')
    for w, p in zip(CB['words'], CB['peaks_deg']): f.write('  {' + ', '.join(map(str, w)) + f'}},  // peak {p:+.1f} deg\n')
    f.write('};\n')
