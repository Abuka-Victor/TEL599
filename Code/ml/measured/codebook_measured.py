"""TEL 599 - 12-beam codebook from the measured phase-shifter lanes (Section 4.10)."""
import numpy as np, json, glob, os
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'data', 'vna', 'full_array')
STATES = ['00', '10', '01', '11']          # phase word 0..3 = 0, 90, 180, 270 deg nominal
def s21(ch, st):
    d = np.loadtxt(f'{D}/ch{ch}_{st}.s2p', comments=['#', '!'])
    f = d[:, 0]; m = (f >= 910e6) & (f <= 921e6)
    return (d[m, 3] + 1j * d[m, 4]).mean()
W = np.array([[s21(ch, st) for st in STATES] for ch in range(1, 5)])   # (element, word)
kd = np.radians(180.2)                                    # 164 mm at 915 MHz
TH = np.linspace(-90, 90, 721)
E = np.exp(1j * np.outer(np.arange(4), kd * np.sin(np.radians(TH))))  # + angles towards element 4
words = np.array([(a, b, c, d) for a in range(4) for b in range(4) for c in range(4) for d in range(4)])
P = np.array([20*np.log10(np.abs(W[np.arange(4), w] @ E) + 1e-12) for w in words])   # (256, T)
inband = np.abs(TH) <= 72
pk = TH[inband][P[:, inband].argmax(1)]; g = P[:, inband].max(1)
order = np.argsort(-g); sel = []
for i in order:
    if g[i] < g.max() - 4: continue
    if all(abs(pk[i] - pk[j]) >= 9 for j in sel): sel.append(i)
sel = sorted(sel, key=lambda i: pk[i])
print(len(sel), 'beams; peaks', [round(float(pk[i]),1) for i in sel])
print('gains', [round(float(g[i]),2) for i in sel])

# keep the 12 beams that point inside +/-65 deg (covers the +/-60 deg test sector)
sel = [i for i in sel if abs(pk[i]) <= 65]
assert len(sel) == 12, len(sel)
CB_WORDS = words[sel]; CB_PAT = P[sel]; CB_PK = pk[sel]
BROAD = int(np.argmin(np.abs(CB_PK)))
ANG = [-60, -45, -22, 0, 22, 45, 60]
ti = [int(np.argmin(np.abs(TH - a))) for a in ANG]
pred = {a: {'best': int(CB_PAT[:, t].argmax()), 'gain_over_broadside_db': round(float(CB_PAT[:, t].max() - CB_PAT[BROAD, t]), 1)} for a, t in zip(ANG, ti)}
for a in ANG: print(a, pred[a])
os.makedirs('out', exist_ok=True)
np.save('out/cb_patterns.npy', CB_PAT); np.save('out/theta.npy', TH)
json.dump({'peaks_deg': [round(float(x), 1) for x in CB_PK], 'words': CB_WORDS.tolist(), 'broadside_beam': BROAD,
           'predicted': pred,
           'weights_db': np.round(20*np.log10(np.abs(W)), 2).tolist(),
           'weights_deg': np.round(np.degrees(np.angle(W)), 1).tolist()}, open('out/codebook.json', 'w'), indent=1)
for b, (w, p_) in enumerate(zip(CB_WORDS, CB_PK)): print(b, w, round(float(p_), 1))
