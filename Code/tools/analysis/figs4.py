import numpy as np, json, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
OUT='figs'
# ---- bench link
d=np.genfromtxt('../../data/bench/phase0_run1.csv',delimiter=',',skip_header=2)
t=(d[:,0]-d[0,0])/1000; seq=d[:,1]; rssi=d[:,2]; snr=d[:,3]
exp=int(seq[-1]-seq[0]+1); got=len(seq); lost=exp-got
gaps=np.diff(seq)-1; lost_t=t[1:][gaps>0]
res=dict(duration_s=round(float(t[-1]),1),expected=exp,received=got,lost=lost,pdr=round(100*got/exp,1),
 crc_fail=int((d[:,8]==0).sum()),interval_median_ms=float(np.median(np.diff(d[:,0]))),interval_mean_ms=round(float(np.mean(np.diff(d[:,0]))),1),
 rssi_min=float(rssi.min()),rssi_max=float(rssi.max()),rssi_mean=round(float(rssi.mean()),1),rssi_median=float(np.median(rssi)),
 snr_min=float(snr.min()),snr_max=float(snr.max()),snr_mean=round(float(snr.mean()),2),snr_std=round(float(snr.std()),2),
 loss_events=int((gaps>0).sum()),max_consecutive_lost=int(gaps.max()),
 lost_when_rssi_below_m65=int(sum(gaps[i] for i in range(len(gaps)) if gaps[i]>0 and min(rssi[i],rssi[i+1])<-65)))
# segments
for lo,hi in [(0,40),(40,80),(80,110),(110,140)]:
    m=(t>=lo)&(t<hi); print(lo,hi,m.sum(),rssi[m].mean().round(1),snr[m].mean().round(2))
print(json.dumps(res,indent=1)); json.dump(res,open('bench.json','w'),indent=1)
fig,ax=plt.subplots(2,1,figsize=(8,5.0),sharex=True,gridspec_kw={'height_ratios':[1.6,1]})
ax[0].plot(t,rssi,color='#1B2B3A',lw=1.1)
for i,x in enumerate(lost_t): ax[0].axvline(x,color='#C0592A',lw=.8,alpha=.7,label='Lost packet(s)' if i==0 else None)
ax[0].set_ylabel('RSSI (dBm)'); ax[0].grid(alpha=.3); ax[0].legend(loc='lower left',frameon=False,fontsize=8.5)
ax[1].plot(t,snr,color='#2F6DB3',lw=1.0); ax[1].set_ylabel('SNR (dB)'); ax[1].set_xlabel('Time (s)'); ax[1].grid(alpha=.3); ax[1].set_ylim(6,14)
ax[1].set_xlim(0,t[-1])
fig.tight_layout(); fig.savefig(f'{OUT}/f4_bench.png',dpi=220); plt.close(fig)
# ---- ML sweep
sw=json.load(open('../../ml/simulation/sweep.json'))
h=[r['hist'] for r in sw]
fig,ax=plt.subplots(1,2,figsize=(8,3.6))
ax[0].plot(h,[100*r['acc'] for r in sw],'o-',color='#1B2B3A',label='MLP, top-1')
ax[0].plot(h,[100*r['top3'] for r in sw],'s--',color='#2F6DB3',label='MLP, top-3')
ax[0].plot(h,[100*r['greedy_acc'] for r in sw],'^-',color='#C0592A',label='Strongest sounded beam')
ax[0].set_xlabel('Beams sounded per decision'); ax[0].set_ylabel('Accuracy (%)'); ax[0].set_xticks(h); ax[0].set_ylim(0,105); ax[0].grid(alpha=.3); ax[0].legend(frameon=False,fontsize=8.5,loc='lower right'); ax[0].set_title('(a)',fontsize=10)
ax[1].plot(h,[r['pen_mean'] for r in sw],'o-',color='#1B2B3A',label='MLP')
ax[1].plot(h,[r['greedy_pen'] for r in sw],'^-',color='#C0592A',label='Strongest sounded beam')
ax[1].set_xlabel('Beams sounded per decision'); ax[1].set_ylabel('Mean gain penalty (dB)'); ax[1].set_xticks(h); ax[1].set_ylim(0,4.5); ax[1].grid(alpha=.3); ax[1].legend(frameon=False,fontsize=8.5); ax[1].set_title('(b)',fontsize=10)
fig.tight_layout(); fig.savefig(f'{OUT}/f4_sweep.png',dpi=220); plt.close(fig)
