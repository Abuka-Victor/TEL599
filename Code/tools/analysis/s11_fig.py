"""Chapter 4 antenna results from the four NanoVNA .s1p files."""
import numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt, json, os

A = 'antenna_s11/'  # folder with the four dipole .s1p/.s2p files
FILES = {1: '3c96dbde-board1_cal.s1p', 2: 'a9152d50-board2_cal.s1p', 3: 'd77c898f-board3_cal.s1p', 4: '4c7c5cca-board4_cal.s1p'}
OUT = 'figs'
os.makedirs(OUT, exist_ok=True)
COL = {1: '#1B2B3A', 2: '#C0592A', 3: '#2F6DB3', 4: '#2E7D5B'}

def load(fn):
    d = np.loadtxt(A + fn, comments=['#', '!'])
    f = d[:, 0] / 1e6
    g = d[:, 1] + 1j * d[:, 2]
    return f, g

def clean(f, g):
    """Drop the NanoVNA band-switch glitch (895-900 MHz) and isolated spikes."""
    rl = 20 * np.log10(np.abs(g))
    keep = ~((f > 895) & (f < 900.3))
    # isolated spikes: deviation from 7-point running median > 2.5 dB
    med = np.array([np.median(rl[max(0, i - 3):i + 4]) for i in range(len(rl))])
    keep &= (np.abs(rl - med) < 1.2) | ((f > 900) & (f < 912))
    keep &= np.abs(g) < 1.0
    return f[keep], g[keep]

def interp_cross(f, y, level, i0, direction):
    # walk from i0 until y crosses level, linear interpolate
    i = i0
    while 0 < i < len(y) - 1:
        j = i + direction
        if (y[i] - level) * (y[j] - level) <= 0:
            return f[i] + (level - y[i]) * (f[j] - f[i]) / (y[j] - y[i])
        i = j
    return float('nan')

res = {}
data = {}
for b, fn in FILES.items():
    f, g = clean(*load(fn))
    rl = 20 * np.log10(np.abs(g))
    data[b] = (f, g, rl)
    band = (f > 850) & (f < 960)
    i_min = np.where(band)[0][np.argmin(rl[band])]
    g915 = g[np.argmin(np.abs(f - 915))]   # nearest measured point (915.48 MHz)
    rl915 = 20 * np.log10(abs(g915))
    vswr915 = (1 + abs(g915)) / (1 - abs(g915))
    z915 = 50 * (1 + g915) / (1 - g915)
    rls = np.convolve(rl, np.ones(7) / 7, mode='same')   # smoothed, for the -10 dB edges only
    lo = interp_cross(f, rls, -10, i_min, -1)
    hi = interp_cross(f, rls, -10, i_min, +1)
    res[b] = dict(f_min=round(f[i_min], 1), rl_min=round(rl[i_min], 1),
                  vswr_min=round((1 + 10 ** (rl[i_min] / 20)) / (1 - 10 ** (rl[i_min] / 20)), 2),
                  rl_915=round(rl915, 1), vswr_915=round(vswr915, 2),
                  z_915=f'{z915.real:.1f} {"+" if z915.imag >= 0 else "−"} j{abs(z915.imag):.1f}',
                  bw_lo=round(lo, 1), bw_hi=round(hi, 1), bw=round(hi - lo, 1),
                  bw_pct=round(100 * (hi - lo) / ((hi + lo) / 2), 1),
                  power_accepted_915=round(100 * (1 - abs(g915) ** 2), 1))

# ---------------- Figure 4.1: return loss
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
fig, ax = plt.subplots(figsize=(8, 4.6))
for b in FILES:
    f, g, rl = data[b]
    ax.plot(f, rl, color=COL[b], lw=1.5, label=f'Element {b}')
ax.axhline(-10, color='#888', ls='--', lw=1)
ax.text(605, -9.4, '−10 dB (VSWR ≈ 1.9)', color='#666', fontsize=8.5)
ax.axvline(915, color='#B23', ls=':', lw=1.2)
ax.text(917, -31.5, '915 MHz', color='#B23', fontsize=8.5)
ax.set_xlim(600, 1100); ax.set_ylim(-33, 1)
ax.set_xlabel('Frequency (MHz)'); ax.set_ylabel('Return loss, |S$_{11}$| (dB)')
ax.grid(alpha=.3); ax.legend(loc='lower right', frameon=False)
fig.tight_layout(); fig.savefig(f'{OUT}/fig4_1_s11.png', dpi=220); plt.close(fig)

# ---------------- Figure 4.2: zoom 850-980 MHz
fig, ax = plt.subplots(figsize=(8, 4.2))
for b in FILES:
    f, g, rl = data[b]
    m = (f >= 840) & (f <= 990)
    ax.plot(f[m], rl[m], color=COL[b], lw=1.6, label=f'Element {b}')
    ax.plot(res[b]['f_min'], res[b]['rl_min'], 'v', color=COL[b], ms=6)
ax.axhline(-10, color='#888', ls='--', lw=1)
ax.axvline(915, color='#B23', ls=':', lw=1.2)
ax.set_xlim(840, 990); ax.set_ylim(-33, 0)
ax.set_xlabel('Frequency (MHz)'); ax.set_ylabel('Return loss (dB)')
ax.grid(alpha=.3); ax.legend(loc='lower right', frameon=False, ncol=2)
fig.tight_layout(); fig.savefig(f'{OUT}/fig4_2_s11_zoom.png', dpi=220); plt.close(fig)

# ---------------- Figure 4.3: Smith chart
fig, ax = plt.subplots(figsize=(5.6, 5.6))
th = np.linspace(0, 2 * np.pi, 400)
ax.plot(np.cos(th), np.sin(th), color='#999', lw=1)
for r in [0.2, 0.5, 1, 2, 5]:
    c = r / (1 + r); rad = 1 / (1 + r)
    ax.plot(c + rad * np.cos(th), rad * np.sin(th), color='#ddd', lw=.8)
for x in [0.2, 0.5, 1, 2, 5]:
    for s in (1, -1):
        cx, cy, rad = 1, s / x, 1 / x
        pts = cx + rad * np.cos(th) + 1j * (cy + rad * np.sin(th))
        pts = pts[np.abs(pts) <= 1.0001]
        ax.plot(pts.real, pts.imag, '.', color='#ddd', ms=.8)
ax.axhline(0, color='#ddd', lw=.8)
ax.add_patch(plt.Circle((0, 0), 0.316, fill=False, ls='--', color='#888', lw=1))
for b in FILES:
    f, g, rl = data[b]
    ax.plot(g.real, g.imag, color=COL[b], lw=1.2, label=f'Element {b}')
    g915 = np.interp(915, f, g.real) + 1j * np.interp(915, f, g.imag)
    ax.plot(g915.real, g915.imag, 'o', color=COL[b], ms=5, mec='white')
ax.text(0.0, 0.34, '−10 dB circle', ha='center', fontsize=8, color='#666')
ax.set_aspect('equal'); ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05); ax.axis('off')
ax.legend(loc='lower left', frameon=False, fontsize=8.5)
fig.tight_layout(); fig.savefig(f'{OUT}/fig4_3_smith.png', dpi=220); plt.close(fig)

json.dump(res, open(f'{OUT}/antenna_results.json', 'w'), indent=1, ensure_ascii=False)
for b, r in res.items(): print(b, r)
fmins = [r['f_min'] for r in res.values()]
print('mean fmin', np.mean(fmins), 'spread', max(fmins) - min(fmins), 'pct', 100 * (max(fmins) - min(fmins)) / np.mean(fmins))
