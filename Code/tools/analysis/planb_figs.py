"""Chapter 4: phase-shifter (T4) and Plan B analysis and figures.
Reads the two-port Touchstone files in ch4/data and writes figures to figs/ and numbers to planb.json."""
import numpy as np, json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
D = '../../data/vna/planb/'
OUT = 'figs'
F0 = 915.476e6
C = ['#1B2B3A', '#2F6DB3', '#C0592A', '#5B8C3A']

def load(name):
    a = np.loadtxt(D + name + '.s2p', comments='#')
    f = a[:, 0]; s21 = a[:, 3] + 1j * a[:, 4]; s11 = a[:, 1] + 1j * a[:, 2]
    bad = (f > 894.5e6) & (f < 901e6)                       # instrument artefact band (Section 4.3.1)
    return f[~bad], s21[~bad], s11[~bad]

def at(name, w=0):
    f, s21, s11 = load(name)
    if w:  # complex mean over +-w Hz (smooths single-point noise)
        m = abs(f - F0) <= w
        return s21[m].mean(), s11[m].mean()
    i = np.argmin(abs(f - F0)); return s21[i], s11[i]

db = lambda x: 20 * np.log10(abs(x))
deg = lambda x: np.degrees(np.angle(x))
res = {}

# ---------------------------------------------------------------- T4: channel 1, four states
states = [('00', 'A = 0, B = 0', 0), ('10', 'A = 1, B = 0', 90), ('01', 'A = 0, B = 1', 180), ('11', 'A = 1, B = 1', 270)]
ref_f, ref21, _ = load('ch1_00')
rows = []
fig, ax = plt.subplots(1, 2, figsize=(8.4, 3.5))
for k, (code, lab, ideal) in enumerate(states):
    f, s21, s11 = load('ch1_' + code)
    rel = np.unwrap(np.angle(ref21 / s21))                   # phase delay relative to state 00
    rel_deg = np.degrees(rel)
    rel_deg -= 360 * np.round((rel_deg[np.argmin(abs(f - F0))] - ideal) / 360)
    m = (f > 850e6) & (f < 980e6)
    ax[0].plot(f[m] / 1e6, rel_deg[m], color=C[k], lw=1.2, label=f'{lab} (ideal {ideal}°)')
    ax[0].axhline(ideal, color=C[k], lw=.6, ls=':')
    ax[1].plot(f[m] / 1e6, db(s21[m]), color=C[k], lw=1.1, label=lab)
    s, r = at('ch1_' + code)
    ph = float(rel_deg[np.argmin(abs(f - F0))])
    rows.append(dict(state=code, label=lab, ideal=ideal, phase=round(ph, 1), err=round(ph - ideal, 1),
                     il=round(-db(s), 2), s11=round(db(r), 1)))
for a in ax:
    a.axvline(915, color='grey', lw=.7, ls='--'); a.grid(alpha=.3); a.set_xlabel('Frequency (MHz)')
ax[0].set_ylabel('Phase delay relative to state 00 (°)'); ax[0].set_title('(a)', fontsize=10)
ax[0].set_yticks([0, 90, 180, 270]); ax[0].set_ylim(-20, 330); ax[0].legend(frameon=False, fontsize=7.2, loc='lower right', bbox_to_anchor=(1.0, 0.04))
ax[1].set_ylabel('|S$_{21}$| (dB)'); ax[1].set_ylim(-12, -3); ax[1].set_title('(b)', fontsize=10)
ax[1].legend(frameon=False, fontsize=7.5, loc='lower left')
fig.tight_layout(); fig.savefig(f'{OUT}/f4_ch1_states.png', dpi=220); plt.close(fig)
res['ch1'] = rows
# velocity factor from transmission: A path 238 mm, B path 291 mm, reference 177 mm
lam0 = 299792458 / F0 * 1000
for key, dl, ph in [('vf_A', 238 - 177, rows[1]['phase']), ('vf_B', 291 - 177, rows[2]['phase'])]:
    res[key] = round(360 * dl / (lam0 * ph), 3)
res['deg_per_mm_A'] = round(rows[1]['phase'] / 61, 3); res['deg_per_mm_B'] = round(rows[2]['phase'] / 114, 3)
res['additivity_err'] = round(rows[3]['phase'] - rows[1]['phase'] - rows[2]['phase'], 1)

# ---------------------------------------------------------------- Plan B paths
paths = ['e1', 'e3_0', 'e3_1', 'e4_0', 'e4_1', 'A2', 'B2']
P = {}
for n in paths:
    s, r = at(n, w=5.5e6)
    P[n] = s
res['paths'] = {n: dict(db=round(db(P[n]), 2), deg=round(deg(P[n]), 1)) for n in paths}
res['step3'] = round((deg(P['e3_0']) - deg(P['e3_1'])) % 360, 1)
res['step4'] = round((deg(P['e4_0']) - deg(P['e4_1'])) % 360, 1)

kd = np.radians(180.2)                                     # 164 mm spacing at 915 MHz
th = np.radians(np.linspace(-90, 90, 721))
E = np.exp(1j * np.outer(np.arange(4), kd * np.sin(th)))   # + angles towards element 4
def weights(c1, c2, b):
    return np.array([P[c1], P[c2], P['e3_%d' % (b & 1)], P['e4_%d' % (b >> 1)]])
def gains(c1, c2):
    return np.array([np.abs(weights(c1, c2, b) @ E) ** 2 for b in range(4)])
sel = np.abs(np.degrees(th)) <= 60
cab = {'e1': 'Factory (177 mm)', 'A2': 'A type (238 mm)', 'B2': 'B type (291 mm)'}
choice = []
for c1 in cab:
    for c2 in cab:
        G = gains(c1, c2)
        choice.append(dict(c1=cab[c1], c2=cab[c2], min_db=round(10 * np.log10(G[:, sel].max(0).min()), 2),
                           mean_db=round(float(np.mean(10 * np.log10(G[:, sel].max(0)))), 2)))
choice.sort(key=lambda r: -r['min_db'])
res['choice'] = choice

G = gains('B2', 'B2'); Gd = 10 * np.log10(G); env = Gd.max(0); best = Gd.argmax(0)
thd = np.degrees(th)
beams = []
for b in range(4):
    g = Gd[b]
    # local maxima inside +-90
    pk = [i for i in range(1, len(g) - 1) if g[i] >= g[i - 1] and g[i] >= g[i + 1] and g[i] > g.max() - 3]
    secs = []
    inb = (best == b) & sel
    if inb.any():
        idx = np.where(inb)[0]; start = idx[0]
        for i, j in zip(idx[:-1], idx[1:]):
            if j != i + 1: secs.append((thd[start], thd[i])); start = j
        secs.append((thd[start], thd[idx[-1]]))
    beams.append(dict(beam=b, A=b & 1, B=b >> 1, peaks=[round(float(thd[i]), 1) for i in pk],
                      peak_db=round(float(g.max()), 1), sectors=[(round(float(a)), round(float(c))) for a, c in secs]))
res['beams'] = beams
res['env_min_pm60'] = round(float(env[sel].min()), 2)
# predicted test-angle table (pole test angles)
pred = []
for a in [-60, -45, -22, 0, 22, 45, 60]:
    i = np.argmin(abs(thd - a))
    pred.append(dict(angle=a, best=int(best[i]), g=[round(float(x), 1) for x in Gd[:, i]],
                     gain_over_fixed3=round(float(env[i] - Gd[3, i]), 1)))
res['pred'] = pred

# ideal 12-beam envelope for comparison (codebook of Section 3.7, lossless)
cb = [(0,2,0,2),(0,3,0,2),(0,1,3,1),(0,1,3,0),(0,1,2,3),(0,1,1,2),(0,0,0,0),(0,3,3,2),(0,3,2,1),(0,3,1,0),(0,3,1,3),(0,1,0,2)]
env12 = 10 * np.log10(np.max([np.abs(np.exp(-1j * np.radians(90) * np.array(w)) @ E) ** 2 for w in cb], axis=0))
envF = 10 * np.log10(gains('e1', 'e1').max(0))
res['env12_min_pm60'] = round(float(env12[sel].min()), 2)

fig, ax = plt.subplots(1, 2, figsize=(8.6, 4.4))
names = ['Beam 0 (A=0, B=0)', 'Beam 1 (A=1, B=0)', 'Beam 2 (A=0, B=1)', 'Beam 3 (A=1, B=1)']
for b in range(4):
    ax[0].plot(thd, Gd[b], color=C[b], lw=1.2, label=names[b])
ax[0].set_xlim(-90, 90); ax[0].set_ylim(-15, 13); ax[0].set_xticks(range(-90, 91, 30))
ax[0].set_xlabel('Angle from broadside (°)'); ax[0].set_ylabel('Predicted |AF| (dB)'); ax[0].grid(alpha=.3)
ax[0].legend(frameon=False, fontsize=7.5, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=2); ax[0].set_title('(a)', fontsize=10)
ax[1].plot(thd, env12, color='grey', lw=1.1, ls='--', label='Ideal 12-beam codebook (lossless)')
ax[1].plot(thd, env, color=C[0], lw=1.6, label='Plan B, B-type cables (measured)')
ax[1].plot(thd, envF, color=C[2], lw=1.1, label='Plan B, factory cables (measured)')
ax[1].plot(thd, Gd[3], color=C[1], lw=1.0, ls=':', label='Fixed beam 3 only')
ax[1].axvspan(-60, 60, color='#E8EEF5', zorder=0)
ax[1].set_xlim(-90, 90); ax[1].set_ylim(-15, 13); ax[1].set_xticks(range(-90, 91, 30))
ax[1].set_xlabel('Angle from broadside (°)'); ax[1].set_ylabel('Best available |AF| (dB)'); ax[1].grid(alpha=.3)
ax[1].legend(frameon=False, fontsize=7.5, loc='upper center', bbox_to_anchor=(0.5, -0.2), ncol=2); ax[1].set_title('(b)', fontsize=10)
fig.tight_layout(); fig.savefig(f'{OUT}/f4_planb_patterns.png', dpi=220); plt.close(fig)

# ---------------------------------------------------------------- Plan B block diagram
fig, ax = plt.subplots(figsize=(8.4, 3.6)); ax.set_xlim(0, 100); ax.set_ylim(0, 44); ax.axis('off')
def box(x, y, w, h, t, fc='#F2F2F2', fs=8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0.3', fc=fc, ec='#1B2B3A', lw=1))
    ax.text(x + w / 2, y + h / 2, t, ha='center', va='center', fontsize=fs)
def arrow(x1, y1, x2, y2, c='#1B2B3A'):
    ax.annotate('', xy=(x2, y2), xytext=(x1, y1), arrowprops=dict(arrowstyle='->', color=c, lw=1))
ys = [36, 26, 16, 6]
lab = ['Element 1', 'Element 2', 'Element 3', 'Element 4']
mid = ['B-type cable\n291 mm (fixed)', 'B-type cable\n291 mm (fixed)', 'Stage 3: SW1–SW2\n177 mm / 238 mm (0°/90°)', 'Stage 4: SW3–SW4\n177 mm / 291 mm (0°/180°)']
for y, l, m in zip(ys, lab, mid):
    box(2, y - 2.5, 13, 5, l, '#DDE7F3')
    box(24, y - 3, 26, 6, m, '#FFFFFF' if 'fixed' in m else '#FBE9DF', fs=7.5)
    arrow(15.6, y, 23.6, y); arrow(50.4, y, 58.6, 21)
box(59, 15, 14, 12, '4-way\ncombiner', '#F2F2F2')
box(80, 17, 17, 8, 'RFM95W\nreceiver', '#DDE7F3')
arrow(73.4, 21, 79.6, 21)
box(80, 2, 17, 8, 'ESP32-S3\nground station', '#DDE7F3')
arrow(88.5, 10.4, 88.5, 16.6)
ax.plot([79.6, 53, 53], [4.5, 4.5, 16], color='#C0592A', lw=1, ls='--')
ax.plot([53, 50.6], [16, 16], color='#C0592A', lw=1, ls='--'); ax.plot([53, 50.6], [6, 6], color='#C0592A', lw=1, ls='--')
ax.text(66, 6.2, 'GPIO4 → A (SW1, SW2)\nGPIO5 → B (SW3, SW4)', fontsize=7.2, color='#C0592A', ha='center')
fig.tight_layout(); fig.savefig(f'{OUT}/f4_planb_block.png', dpi=220); plt.close(fig)

json.dump(res, open('planb.json', 'w'), indent=1)
print(json.dumps(res, indent=1))
