"""Chapter 4: analysis of the outdoor static (tripod) test of the interim four-beam array.
Reads the ground-station logs in ch4/pole, compares them with the predictions of planb.json,
and writes figures to figs/ and numbers to pole.json."""
import numpy as np, json, re, os, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
H = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(H, '..', 'figs')
C = ['#1B2B3A', '#2F6DB3', '#C0592A', '#5B8C3A']
PAT = re.compile(r'^(\d+),(\d+),(sweep|fixed|adapt),(\d),(-?\d+),([\d.]+),([01])$')

def load(name, mode):
    rows = []
    for line in open(os.path.join(H, 'pole', name + '.txt')):
        m = PAT.match(line.strip())
        if m and m[3] == mode:
            rows.append((int(m[1]), int(m[2]), int(m[4]), int(m[5]), float(m[6]), int(m[7])))
    return np.array(rows, dtype=float)

def pdr(r):
    seq = r[:, 1]
    expected = seq.max() - seq.min() + 1
    return len(seq), int(expected), 100 * len(seq) / expected

pred = {p['angle']: p for p in json.load(open(os.path.join(H, 'planb.json')))['pred']}
angles = [-60, -45, -22, 0, 22, 45, 60]
res = {'sweep': [], 'runs': {}}
for a in angles:
    r = load('sweep_%s' % (('+%d' % a) if a > 0 else str(a)), 'sweep')
    m = [float(r[r[:, 2] == b, 3].mean()) for b in range(4)]
    s = [float(r[r[:, 2] == b, 3].std()) for b in range(4)]
    n, e, d = pdr(r)
    pg = pred[a]['g']
    res['sweep'].append(dict(angle=a, mean=[round(x, 1) for x in m], std=[round(x, 1) for x in s],
                             best=int(np.argmax(m)), pred_best=int(np.argmax(pg)), pred=pg,
                             adv=round(max(m) - m[3], 1), pred_adv=pred[a]['gain_over_fixed3'],
                             n=n, expected=e, pdr=round(d, 1), snr=round(float(r[:, 4].mean()), 2)))
# common offset between measured RSSI and predicted |AF|^2
M = np.array([x['mean'] for x in res['sweep']]); P = np.array([x['pred'] for x in res['sweep']])
off = float((M - P).mean()); res['offset'] = round(off, 1)
res['rms'] = round(float(np.sqrt(((M - P - off) ** 2).mean())), 1)
# relative (to best beam at each angle) error, which removes the effect of angle-dependent path differences
Mr = M - M.max(1, keepdims=True); Pr = P - P.max(1, keepdims=True)
res['rms_rel'] = round(float(np.sqrt(((Mr - Pr) ** 2).mean())), 1)
res['agree_best'] = int(sum(x['best'] == x['pred_best'] for x in res['sweep']))
res['mean_adv'] = round(float(np.mean([x['adv'] for x in res['sweep']])), 1)
res['mean_pred_adv'] = round(float(np.mean([x['pred_adv'] for x in res['sweep']])), 1)
res['spread'] = [round(float(max(x['mean']) - min(x['mean'])), 1) for x in res['sweep']]

for name in ['fixed3_0', 'fixed3_+45', 'adapt_0', 'adapt_+45']:
    mode = 'fixed' if name.startswith('fixed') else 'adapt'
    r = load(name, mode)
    n, e, d = pdr(r)
    use = np.bincount(r[:, 2].astype(int), minlength=4)
    res['runs'][name] = dict(n=n, expected=e, pdr=round(d, 1), mean=round(float(r[:, 3].mean()), 1),
                            snr=round(float(r[:, 4].mean()), 2), use=[int(u) for u in use],
                            dur=round((r[-1, 0] - r[0, 0]) / 1000, 1))
# adaptive decisions
for name in ['adapt_0', 'adapt_+45']:
    dec = re.findall(r'-> beam (\d)', open(os.path.join(H, 'pole', name + '.txt')).read())
    res['runs'][name]['decisions'] = [int(x) for x in dec]
lk = load('leak_0', 'sweep')
res['leak'] = dict(mean=[round(float(lk[lk[:, 2] == b, 3].mean()), 1) for b in range(4)], n=len(lk))

# ------------------------------------------------------------------ figures
fig, ax = plt.subplots(1, 2, figsize=(8.6, 4.3))
th = np.linspace(-90, 90, 721)
kd = np.radians(180.2)
# predicted curves from the stored path measurements
pb = json.load(open(os.path.join(H, 'planb.json')))
D = os.path.join(H, 'data')
def at(n):
    a = np.loadtxt(os.path.join(D, n + '.s2p'), comments='#'); f = a[:, 0]
    s = a[:, 3] + 1j * a[:, 4]; ok = ~((f > 894.5e6) & (f < 901e6)); f, s = f[ok], s[ok]
    return s[abs(f - 915.476e6) <= 5.5e6].mean()
Pth = {n: at(n) for n in ['B2', 'e3_0', 'e3_1', 'e4_0', 'e4_1']}
E = np.exp(1j * np.outer(np.arange(4), kd * np.sin(np.radians(th))))
names = ['Beam 0', 'Beam 1', 'Beam 2', 'Beam 3']
for b in range(4):
    w = np.array([Pth['B2'], Pth['B2'], Pth['e3_%d' % (b & 1)], Pth['e4_%d' % (b >> 1)]])
    g = 10 * np.log10(np.abs(w @ E) ** 2)
    ax[0].plot(th, g + off, color=C[b], lw=1.1, label=names[b] + ' (predicted)')
    ax[0].plot(angles, M[:, b], 'o', color=C[b], ms=5, mec='white', mew=.6, label=names[b] + ' (measured)')
ax[0].set_xlim(-70, 70); ax[0].set_ylim(-72, -36); ax[0].set_xticks(angles)
ax[0].set_xlabel('Angle (°, + towards element 4)'); ax[0].set_ylabel('RSSI (dBm)'); ax[0].grid(alpha=.3)
ax[0].set_title('(a)', fontsize=10)
ax[0].legend(frameon=False, fontsize=7, ncol=2, loc='upper center', bbox_to_anchor=(0.5, -0.17))
x = np.arange(len(angles)); w = .38
ax[1].bar(x - w / 2, [s['adv'] for s in res['sweep']], w, color=C[1], label='Measured')
ax[1].bar(x + w / 2, [s['pred_adv'] for s in res['sweep']], w, color='#B9C7D8', label='Predicted')
for i, s in enumerate(res['sweep']):
    ax[1].text(i - w / 2, s['adv'] + .3, str(s['best']), ha='center', fontsize=7.5, color=C[1])
ax[1].set_xticks(x); ax[1].set_xticklabels([('%+d' % a) if a else '0' for a in angles])
ax[1].set_xlabel('Angle (°)'); ax[1].set_ylabel('Best beam minus beam 3 (dB)'); ax[1].grid(alpha=.3, axis='y')
ax[1].set_title('(b)', fontsize=10); ax[1].legend(frameon=False, fontsize=7.5, loc='upper center', bbox_to_anchor=(0.5, -0.17), ncol=2)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'f4_pole.png'), dpi=220); plt.close(fig)

json.dump(res, open(os.path.join(H, 'pole.json'), 'w'), indent=1)
print(json.dumps({k: v for k, v in res.items() if k != 'sweep'}, indent=1))
for s in res['sweep']:
    print(s['angle'], s['mean'], 'best', s['best'], 'pred', s['pred_best'], 'adv', s['adv'], s['pred_adv'], 'pdr', s['pdr'], s['n'], s['expected'], 'std', s['std'])
