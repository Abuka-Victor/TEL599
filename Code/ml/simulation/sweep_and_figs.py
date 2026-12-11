"""Sensitivity sweep over soundings-per-decision + codebook pattern figure."""
import numpy as np, tensorflow as tf, json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

rng = np.random.default_rng(231398); tf.random.set_seed(231398)

N_EL, D_LAMBDA = 4, 0.5
PHASES = np.arange(4) * (np.pi/2)
THETA  = np.deg2rad(np.linspace(-90, 90, 361))
THETA_DEG = np.rad2deg(THETA)

def af(pw):
    phi = PHASES[np.asarray(pw)]; n = np.arange(N_EL)[:, None]
    psi = 2*np.pi*D_LAMBDA*np.sin(THETA)[None, :]
    return 20*np.log10(np.abs(np.exp(1j*(n*psi + phi[:, None])).sum(axis=0)) + 1e-12)

states   = [(0,a,b,c) for a in range(4) for b in range(4) for c in range(4)]
patterns = np.array([af(s) for s in states])
peaks    = THETA_DEG[patterns.argmax(axis=1)]
gains    = patterns.max(axis=1)
cb = []
for i in np.argsort(-gains):
    if gains[i] < gains.max()-4.0: continue
    if all(abs(peaks[i]-peaks[j]) >= 9.0 for j in cb): cb.append(i)
cb = sorted(cb, key=lambda i: peaks[i])
N_BEAMS = len(cb)
CB_PAT, CB_PEAKS, CB_ST = patterns[cb], peaks[cb], np.array([states[i] for i in cb])

THETA_GRID = np.arange(-70, 70.01, 0.25)
GAIN = np.array([[CB_PAT[b, np.argmin(np.abs(THETA_DEG-th))] for b in range(N_BEAMS)]
                 for th in THETA_GRID])

def make(n, hist):
    X = np.zeros((n, 2*N_BEAMS), np.float32); y = np.zeros(n, np.int32); ti_ = np.zeros(n, int)
    for i in range(n):
        ti = rng.integers(len(THETA_GRID)); pl = rng.uniform(70, 110)
        tried = rng.choice(N_BEAMS, size=hist, replace=False)
        r = 14 + GAIN[ti, tried] - 6.5 - pl + rng.normal(0, 2.0, hist)
        X[i, tried] = (r - r.mean())/10.0
        X[i, N_BEAMS+tried] = 1.0
        y[i] = int(np.argmax(GAIN[ti])); ti_[i] = ti
    return X, y, ti_

rows = []
for hist in [3, 4, 6, 8]:
    Xtr, ytr, _ = make(40000, hist)
    Xte, yte, tite = make(6000, hist)
    m = tf.keras.Sequential([tf.keras.layers.Input(shape=(2*N_BEAMS,)),
                             tf.keras.layers.Dense(32, activation="relu"),
                             tf.keras.layers.Dense(16, activation="relu"),
                             tf.keras.layers.Dense(N_BEAMS, activation="softmax")])
    m.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
              loss="sparse_categorical_crossentropy", metrics=["accuracy"])
    m.fit(Xtr, ytr, epochs=45, batch_size=128, verbose=0)
    p = m.predict(Xte, verbose=0)
    pred = p.argmax(1)
    acc  = (pred == yte).mean()
    t3   = np.mean([t in r for t, r in zip(yte, np.argsort(-p,1)[:, :3])])
    pen  = GAIN[tite, yte] - GAIN[tite, pred]
    sound = Xte[:, N_BEAMS:] > 0.5
    gsel  = np.where(sound, Xte[:, :N_BEAMS], -9e9).argmax(1)
    peng  = GAIN[tite, yte] - GAIN[tite, gsel]
    rows.append(dict(hist=hist, acc=float(acc), top3=float(t3),
                     pen_mean=float(pen.mean()), pen_p95=float(np.percentile(pen, 95)),
                     greedy_acc=float((gsel == yte).mean()), greedy_pen=float(peng.mean())))
    print(f"hist={hist}: top1 {acc*100:5.2f}%  top3 {t3*100:5.2f}%  "
          f"penalty mean {pen.mean():.2f} dB p95 {np.percentile(pen,95):.2f} dB  | "
          f"greedy top1 {(gsel==yte).mean()*100:5.2f}% pen {peng.mean():.2f} dB")

json.dump(rows, open("ml_out/sweep.json", "w"), indent=2)

# ================= FIGURE: codebook patterns =================
DARK, MUTED, LINE = "#16293A", "#4A5568", "#DFDED6"
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.6, 5.0),
                               gridspec_kw={"width_ratios": [1.35, 1]})
plt.rcParams["font.family"] = "DejaVu Sans"

cmap = plt.get_cmap("viridis")
for i in range(N_BEAMS):
    ax1.plot(THETA_DEG, CB_PAT[i], lw=1.6, color=cmap(i/(N_BEAMS-1)), alpha=0.95)
ax1.set_xlim(-90, 90); ax1.set_ylim(-6, 14)
ax1.set_xticks(range(-90, 91, 30))
ax1.set_xlabel("Bearing from broadside (degrees)", fontsize=10, color=MUTED)
ax1.set_ylabel("Array factor (dB)", fontsize=10, color=MUTED)
ax1.set_title(f"{N_BEAMS}-beam codebook from 64 realisable two-bit states",
              fontsize=11.5, color=DARK, weight="bold", pad=10)
ax1.axhline(12.04, ls=":", lw=1, color=MUTED)
ax1.text(-88, 12.5, "12.04 dB = ideal 4-element coherent gain", fontsize=8.5, color=MUTED)
ax1.grid(alpha=0.22, lw=0.6)
for s in ax1.spines.values(): s.set_color(LINE)
ax1.tick_params(colors=MUTED, labelsize=9)

h = [r["hist"] for r in rows]
ax2.plot(h, [r["acc"]*100 for r in rows], "o-", lw=2.1, ms=7, color="#2E7D5B", label="MLP top-1")
ax2.plot(h, [r["top3"]*100 for r in rows], "s--", lw=1.6, ms=6, color="#2E7D5B",
         alpha=0.55, label="MLP top-3")
ax2.plot(h, [r["greedy_acc"]*100 for r in rows], "^-", lw=2.1, ms=7, color="#C0792A",
         label="strongest sounded")
ax2.axhline(100/N_BEAMS, ls=":", lw=1.2, color=MUTED)
ax2.text(3.05, 100/N_BEAMS+1.6, "random guess", fontsize=8.5, color=MUTED)
ax2.set_xticks(h); ax2.set_ylim(0, 104)
ax2.set_xlabel("Beams sounded per decision (of 12)", fontsize=10, color=MUTED)
ax2.set_ylabel("Correct beam selected (%)", fontsize=10, color=MUTED)
ax2.set_title("Selector accuracy vs. sounding budget", fontsize=11.5, color=DARK,
              weight="bold", pad=10)
ax2.legend(fontsize=9, frameon=False)
ax2.grid(alpha=0.22, lw=0.6)
for s in ax2.spines.values(): s.set_color(LINE)
ax2.tick_params(colors=MUTED, labelsize=9)

fig.tight_layout()
fig.savefig("fig/codebook.png", dpi=190, facecolor="white")
print("\nwrote fig/codebook.png")
