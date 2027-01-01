"""Does learning from its own recent misses help? Each correction uses only misses whose SOFR was already published at 7:00 on the forecast day. Choice made on targets before 24 Jun 2026."""
import pandas as pd,numpy as np
R=pd.read_csv('data/replay.csv'); I=pd.read_csv('raw/fred_IORB.csv').set_index('observation_date').IORB
R=R[R.actual.notna()].copy(); R['y']=(R.actual-R.d.map(I))*100; R['p0']=(R.f-R.iorb)*100; R['m']=R.y-R.p0; R['L']=(R.lo-R.iorb)*100; R['U']=(R.hi-R.iorb)*100
def ew(x,h): w=.5**(np.arange(len(x))[::-1]/h); return (w*x).sum()/w.sum()
V={'none':lambda k,r:0.}
for n in (5,10,20,40): 
    for s in (.3,.5,.8): V[f'mean{n} x{s}']=lambda k,r,n=n,s=s:s*k.m.tail(n).mean()
for h in (3,5,10): 
    for s in (.3,.5,.8): V[f'decay{h} x{s}']=lambda k,r,h=h,s=s:s*ew(k.m.values[-60:],h)
for s in (.3,.5): V[f'median10 x{s}']=lambda k,r,s=s:s*k.m.tail(10).median()
def same(k,r,s):
    q=k[(k.gse==r.gse)&(k.me==r.me)&((k.supply>20)==(r.supply>20))].m.tail(15); return s*q.mean()*len(q)/(len(q)+10) if len(q) else 0.
for s in (.5,1.): V[f'same kind of day x{s}']=lambda k,r,s=s:same(k,r,s)
V['only after 5 same-side misses']=lambda k,r:(.5*k.m.tail(5).mean() if len(k)>=5 and abs(np.sign(k.m.tail(5)).sum())==5 else 0.)
V['only when bias is clear (t>2)']=lambda k,r:(lambda q:.5*q.mean() if len(q)>=10 and abs(q.mean())>2*q.std()/len(q)**.5 else 0.)(k.m.tail(10))
out=[]
for h in (1,5):
    z=R[R.h==h].sort_values('d').reset_index(drop=True); C={n:[] for n in V}
    for r in z.itertuples():
        k=z[z.d<=r.last_date]
        for n,f in V.items(): c=f(k,r) if len(k)>=10 else 0.; C[n].append(0. if c!=c else c)
    for n in V:
        e=z.m-np.array(C[n]); f=lambda q:(round(e[q].abs().mean(),3),round((e[q]**2).mean()**.5,3),round(e[q].mean(),2)); dv=(z.d>='2024-07-01')&(z.d<'2026-06-24'); lt=z.d>='2026-06-24'; q4=z.d>='2026-10-01'
        a,b,c=f(dv),f(lt),f(q4); out.append(dict(h=h,rule=n,dev=a[0],dev_rmse=a[1],dev_bias=a[2],later=b[0],later_bias=b[2],last_qtr=c[0],last_qtr_bias=c[2]))
O=pd.DataFrame(out); O.to_csv('data/learning_test.csv',index=False); 
for h in (1,5): print(O[O.h==h].sort_values('dev').head(9).to_string(),'\n',O[(O.h==h)&(O.rule=='none')].to_string(header=False))
# adaptive range width
for h in (1,5):
    z=R[R.h==h].sort_values('d').reset_index(drop=True)
    for n in (0,20,40,60):
        g=[]
        for r in z.itertuples():
            k=z[z.d<=r.last_date].tail(n) if n else z[:0]; s=1.
            if len(k)>=n and n: u=np.where(k.y>k.p0,(k.y-k.p0)/(k.U-k.p0).clip(lower=.5),(k.p0-k.y)/(k.p0-k.L).clip(lower=.5)); s=float(np.clip(1+.5*(np.quantile(u,.8)-1),.8,1.6))
            g.append(s)
        g=np.array(g); lo=z.p0-(z.p0-z.L)*g; hi=z.p0+(z.U-z.p0)*g; c=(z.y>=lo-1e-6)&(z.y<=hi+1e-6); pin=lambda q,t:np.where(z.y>=q,t*(z.y-q),(1-t)*(q-z.y)); P=pin(lo,.1)+pin(hi,.9); dv=(z.d>='2024-07-01')&(z.d<'2026-06-24'); 
        print('range',h,n,'dev cover %.3f pinball %.3f | later %.3f %.3f | last qtr %.3f width %.1f'%(c[dv].mean(),P[dv].mean(),c[~dv&(z.d>'2026')].mean(),P[z.d>='2026-06-24'].mean(),c[z.d>='2026-10-01'].mean(),(hi-lo)[z.d>='2026-10-01'].mean()))
