import numpy as np
exec(open('sim2.py').read().split('best=[]')[0])
for p in [(143.26,143.26),(143.26,137),(137,143.26),(-17.9,-17.9)]:
  s,G=score(*p,a12=-1.33)
  print(p, 'min',round(s,2),'peaks',[round(np.degrees(th[g.argmax()])) for g in G],[round(10*np.log10(g.max()),1) for g in G])
  mx=10*np.log10(G.max(0)); bb=G.argmax(0)
  for a in [-60,-45,-30,-15,0,15,30,45,60]:
    i=np.argmin(abs(np.degrees(th)-a)); print('   ',a,round(mx[i],1),'beam',bb[i])
