import json, re, sys, statistics as st, os
D=sys.argv[1]; cb=json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'ml', 'measured', 'out', 'codebook.json')))
pred=cb['predicted']
def load(fn):
    rows=[]
    for ln in open(os.path.join(D,fn),encoding='utf-8',errors='replace'):
        p=ln.strip().split(',')
        if len(p)==7:
            try: rows.append((int(p[0]),int(p[1]),p[2],int(p[3]),int(p[4]),float(p[5]),p[6]))
            except: pass
    return rows
res={}
print("angle | n | missed | best | pred | 2nd | margin | b6 | best-b6 | pred gain | rssi per beam")
for a in [-60,-45,-22,0,22,45,60]:
    tag='0' if a==0 else f'{a:+d}'
    fn=f'sweep_{tag}.txt'
    if not os.path.exists(os.path.join(D,fn)): continue
    r=load(fn); seqs=[x[1] for x in r]; missed=sum(max(0,b-a_-1) for a_,b in zip(seqs,seqs[1:]))
    per={b:[x[4] for x in r if x[3]==b] for b in range(12)}
    m={b:st.mean(v) for b,v in per.items() if v}
    sd={b:st.pstdev(v) for b,v in per.items() if v}
    order=sorted(m,key=lambda b:-m[b]); best=order[0]
    p=pred[str(a)]
    res[a]=dict(n=len(r),missed=missed,mean={b:round(m[b],2) for b in m},sd={b:round(sd[b],2) for b in sd},best=best,second=order[1],margin=round(m[best]-m[order[1]],2),
                gain=round(m[best]-m[6],2),pred_best=p['best'],pred_gain=p['gain_over_broadside_db'],
                pred_beam_meas=round(m[p['best']],2),pred_beam_loss=round(m[best]-m[p['best']],2))
    print(a,len(r),missed,best,p['best'],order[1],res[a]['margin'],round(m[6],1),res[a]['gain'],p['gain_over_broadside_db'],' '.join(f"{b}:{m[b]:.1f}" for b in range(12)))
# modes
print()
for a in [0,-45,22,45]:
    tag='0' if a==0 else f'{a:+d}'
    sw=res.get(a)
    for mode in ['fixed6','adapt','ml']:
        fn=f'{mode}_{tag}.txt'
        if not os.path.exists(os.path.join(D,fn)): continue
        r=load(fn); rs=[x[4] for x in r]
        dec=[]
        for ln in open(os.path.join(D,fn),encoding='utf-8',errors='replace'):
            mm=re.search(r'-> beam (\d+)(?: \((\d+) us\))?',ln)
            if mm: dec.append((int(mm.group(1)),int(mm.group(2)) if mm.group(2) else None))
        beams=[d[0] for d in dec]; us=[d[1] for d in dec if d[1]]
        # loss vs best from sweep for each decision
        loss=[round(sw['mean'][sw['best']]-sw['mean'][b],2) for b in beams] if sw else []
        print(a,mode,'n',len(r),'mean all',round(st.mean(rs),2),'decisions',beams,'us',(min(us),max(us),round(st.mean(us),1)) if us else '', 'loss vs sweep-best',loss, 'mean loss', round(st.mean(loss),2) if loss else '')
        res.setdefault('modes',{})[f'{mode}_{a}']=dict(n=len(r),mean=round(st.mean(rs),2),decisions=beams,us=us,loss=loss)
r=load('leak_0.txt'); print('\nleak',len(r),round(st.mean([x[4] for x in r]),2), 'range',min(x[4] for x in r),max(x[4] for x in r))
res['leak']=dict(n=len(r),mean=round(st.mean([x[4] for x in r]),2))
json.dump(res,open('outdoor12_results.json','w'),indent=1,default=str)
