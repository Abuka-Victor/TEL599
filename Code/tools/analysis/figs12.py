import numpy as np, json, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10})
C=['#1B2B3A','#2F6DB3','#C0592A','#5B8C3A']
P=np.load('out/cb_patterns.npy'); th=np.load('out/theta.npy'); cb=json.load(open('out/codebook.json'))
R=json.load(open('outdoor12_results.json'))
# Figure: predicted patterns
fig,ax=plt.subplots(figsize=(8.4,3.9))
top=P.max()
for b in range(12):
    g=P[b]-top
    ax.plot(th,g,color=C[1] if b!=6 else C[0],lw=1.0 if b!=6 else 1.6,alpha=.9)
    i=np.argmax(P[b]); ax.text(th[i],g[i]+0.8,str(b),ha='center',fontsize=8,color=C[0])
ax.plot(th,P.max(axis=0)-top,color=C[2],lw=1.2,ls='--',label='Envelope (best beam at each angle)')
ax.axvspan(-60,60,color='#E8EEF5',zorder=0)
ax.set_xlim(-90,90); ax.set_ylim(-30,3); ax.set_xticks(range(-90,91,15))
ax.set_xlabel('Bearing (°), positive towards element 4'); ax.set_ylabel('Array factor relative to peak (dB)')
ax.grid(alpha=.3); ax.legend(frameon=False,fontsize=8,loc='lower center')
fig.tight_layout(); fig.savefig('figs/f4_cb12_patterns.png',dpi=220); plt.close(fig)

# Figure: outdoor results
ang=[-60,-45,-22,0,22,45,60]
M=np.array([[R[str(a)]['mean'][str(b)] for b in range(12)] for a in ang])
rel=M-M.max(axis=1,keepdims=True)
fig,ax=plt.subplots(1,2,figsize=(8.8,3.9),gridspec_kw={'width_ratios':[1.35,1]})
im=ax[0].imshow(rel,cmap='Blues',vmin=-12,vmax=0,aspect='auto')
for r,a in enumerate(ang):
    pb=R[str(a)]['pred_best']; mb=R[str(a)]['best']
    ax[0].add_patch(plt.Rectangle((pb-.5,r-.5),1,1,fill=False,ec=C[2],lw=1.8))
    ax[0].plot(mb,r,'o',color='white',ms=5,mec=C[0],mew=1)
    for b in range(12):
        v=rel[r,b]
        ax[0].text(b,r,f'{v:.0f}' if v<-0.05 else '0',ha='center',va='center',fontsize=6.5,color='white' if v>-5 else C[0]) if False else None
ax[0].set_xticks(range(12)); ax[0].set_yticks(range(7)); ax[0].set_yticklabels([f'{a:+d}°' if a else '0°' for a in ang])
ax[0].set_xlabel('Beam'); ax[0].set_ylabel('Bearing'); ax[0].set_title('(a)',fontsize=10)
cbar=fig.colorbar(im,ax=ax[0],fraction=.046,pad=.03); cbar.set_label('RSSI relative to strongest beam (dB)',fontsize=8); cbar.ax.tick_params(labelsize=8)
from matplotlib.lines import Line2D
ax[0].legend(handles=[Line2D([],[],marker='o',ls='',color='white',mec=C[0],ms=6,label='Strongest measured'),
                      plt.Rectangle((0,0),1,1,fill=False,ec=C[2],lw=1.8,label='Predicted best')],
             frameon=False,fontsize=7.5,loc='upper center',bbox_to_anchor=(0.5,-0.18),ncol=2)
x=np.arange(7); w=.38
meas=[R[str(a)]['gain'] for a in ang]; pred=[R[str(a)]['pred_gain'] for a in ang]
cap=15
ax[1].bar(x-w/2,[min(m,cap) for m in meas],w,color=C[1],label='Measured')
ax[1].bar(x+w/2,pred,w,color='#B9C7D8',label='Predicted')
for i,a in enumerate(ang):
    m=meas[i]; ax[1].text(i-w/2,min(m,cap)+.3,str(R[str(a)]['best']),ha='center',fontsize=7.5,color=C[1])
    if m>cap: ax[1].text(i-w/2,cap-1.6,f'{m:.1f}',ha='center',fontsize=7,color='white',rotation=90)
ax[1].set_xticks(x); ax[1].set_xticklabels([f'{a:+d}°' if a else '0°' for a in ang]); ax[1].set_ylim(0,cap+1.5)
ax[1].set_ylabel('Best beam above beam 6 (dB)'); ax[1].set_xlabel('Bearing'); ax[1].grid(axis='y',alpha=.3)
ax[1].set_title('(b)',fontsize=10); ax[1].legend(frameon=False,fontsize=7.5,loc='upper center',bbox_to_anchor=(0.5,-0.18),ncol=2)
fig.tight_layout(); fig.savefig('figs/f4_outdoor12.png',dpi=220); plt.close(fig)
print('ok')
