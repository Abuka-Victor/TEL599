import numpy as np, json
A='antenna_s11/'  # folder with the measured antenna files
def load(fn):
    d=np.loadtxt(A+fn,comments=['#','!']); return d[:,0]/1e6, d[:,1]+1j*d[:,2]
out={}
# --- VF per band
f,ga=load('deaa19ff-cable_A.s1p'); _,gb=load('9cdee28e-cable_B.s1p')
dphi=np.degrees(np.angle(gb/ga))%360
vf=720*40/((3e5/f)*dphi)
ok=~((f>894)&(f<901))
rows=[]
for lo,hi in [(600,700),(700,800),(800,894),(901,960),(960,1040)]:
    m=(f>=lo)&(f<hi)&ok
    rows.append(dict(band=f'{lo}–{hi}',n=int(m.sum()),dphi=round(float(np.median(dphi[m])),1),vf=round(float(np.median(vf[m])),3),iqr=[round(float(np.percentile(vf[m],25)),3),round(float(np.percentile(vf[m],75)),3)]))
m=(f>=600)&(f<1040)&ok
out['vf_rows']=rows; out['vf_median_all']=round(float(np.median(vf[m])),3); out['vf_p10_p90']=[round(float(np.percentile(vf[m],10)),3),round(float(np.percentile(vf[m],90)),3)]
out['gamma_gt1_pct_A']=round(100*float((abs(ga[m])>1).mean()),1); out['gamma_gt1_pct_B']=round(100*float((abs(gb[m])>1).mean()),1)
m9=(f>905)&(f<925); out['vf_905_925']=round(float(np.median(vf[m9])),3); out['dphi_905_925']=round(float(np.median(dphi[m9])),1)
# --- device-cal vs cable-end cal
pre={1:'40a92f94-board1.s1p',2:'e2b9272f-board2.s1p',3:'753c45a6-board3.s1p',4:'8114385d-board4.s1p'}
post={1:'3c96dbde-board1_cal.s1p',2:'a9152d50-board2_cal.s1p',3:'d77c898f-board3_cal.s1p',4:'4c7c5cca-board4_cal.s1p'}
cmp={}
for b in pre:
    r={}
    for k,fn in (('pre',pre[b]),('post',post[b])):
        ff,g=load(fn); rl=20*np.log10(abs(g)); keep=~((ff>895)&(ff<900.3))&(abs(g)<1); ff,rl=ff[keep],rl[keep]
        band=(ff>850)&(ff<960); i=np.where(band)[0][np.argmin(rl[band])]
        r[k]=dict(n=len(ff),step=round(float(np.median(np.diff(ff))),3),fmin=round(float(ff[i]),1),rlmin=round(float(rl[i]),1),rl915=round(float(rl[np.argmin(abs(ff-915))]),1),f915=round(float(ff[np.argmin(abs(ff-915))]),2))
    cmp[b]=r
out['cal_compare']=cmp
ff,g=load(post[1]); out['npts']=len(ff); out['fstart']=float(ff[0]); out['fstop']=float(ff[-1]); out['n_glitch']=int(((ff>895)&(ff<900.3)).sum())
json.dump(out,open('analysis.json','w'),indent=1,ensure_ascii=False); print(json.dumps(out,indent=1,ensure_ascii=False))
