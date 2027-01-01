"""Round two on development data: ensembles, then drop-one-source ablation of the chosen pair."""
import importlib.util,numpy as np,pandas as pd
from joblib import Parallel,delayed
def L():
    s=importlib.util.spec_from_file_location('m','code/30_models.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
G={'Calendar (month/quarter-end, tax, mid-month, GSE, weekday)':lambda c:c[:2] in('D_','L_'),'Seasonal analogue':lambda c:c.startswith('ana'),'Treasury settlements':lambda c:'settle' in c,'GC, DVP and tri-party repo (OFR)':lambda c:c.startswith(('gcf','dvp','tri')),'SOFR percentiles and volume':lambda c:c.startswith(('sofr_','vol_')),'TGCR':lambda c:c.startswith('tgcr'),'Fed funds (EFFR)':lambda c:c.startswith('effr'),'Standing repo and ON RRP':lambda c:c.startswith(('srf','rrp')),'Reserves, Fed assets, foreign RRP':lambda c:c.startswith(('reserves','fed_','foreign')),'TGA and tax receipts':lambda c:c.startswith(('tga','tax_')),'Bills, VIX, dealer positions':lambda c:c.startswith(('bill','vix','dealer')),'FOMC':lambda c:c.startswith('fomc')}
def job(h,n):
    m=L(); M,ALL=m.load(); M=M[M.D<m.HO]
    drop=G[n[5:]] if n.startswith('drop:') else (lambda c:False)
    A=[c for c in ALL if not drop(c)]; S=[c for c in m.SMALL if not drop(c)]
    class R2(m.RidgeM):
        def X(s,d):
            x=super().X(d); return x[[c for c in x if not drop(c.replace('_x_vol',''))]]
    hi=m.HO-pd.Timedelta(days=1); f={'ridge_interact':lambda:R2(S,interact=True),'ridge_int_recent':lambda:R2(S,interact=True,half=365),'lgb_norm':lambda:m.LGB(A,norm=True),'lgb_norm_l2':lambda:m.LGB(A,norm=True,obj='l2'),'lgb_norm_small':lambda:m.LGB(S,norm=True),'lgb_norm_recent':lambda:m.LGB(A,norm=True,half=365)}
    if n in f: return h,n,m.walk(M,h,f[n],m.START,hi)[['T','D','D_me','dy','pred']]
    a=m.walk(M,h,f['ridge_interact'],m.START,hi); b=m.walk(M,h,lambda:m.LGB(A,norm=True,seeds=2),m.START,hi); a['pred']=(a.pred+b.pred)/2; return h,n,a[['T','D','D_me','dy','pred']]
J=[(h,n) for h in(1,5) for n in ['ridge_interact','ridge_int_recent','lgb_norm','lgb_norm_l2','lgb_norm_small','lgb_norm_recent','full']+['drop:'+g for g in G]]
R=Parallel(2,verbose=0)(delayed(job)(*j) for j in J); P={(h,n):d for h,n,d in R}
for h in(1,5):
    for a,b in [('ridge_interact','lgb_norm'),('ridge_interact','lgb_norm_l2'),('ridge_interact','lgb_norm_recent'),('ridge_int_recent','lgb_norm_recent'),('lgb_norm','lgb_norm_l2')]: d=P[(h,a)].copy(); d['pred']=(d.pred+P[(h,b)].pred)/2; P[(h,a+' + '+b)]=d
o=[]
for (h,n),d in P.items(): e=d.pred-d.dy; o.append(dict(h=h,model=n,n=len(e),MAE=e.abs().mean(),RMSE=(e**2).mean()**.5,bias=e.mean(),MAE_me=e[d.D_me==1].abs().mean(),MAE_spike=e[d.dy>5].abs().mean()))
o=pd.DataFrame(o).sort_values(['h','MAE']); o.to_csv('data/dev_selection2.csv',index=False); print(o.round(3).to_string())
b=pd.read_csv('data/dev_selection.csv'); print(b[b.model.str.contains('BENCH|analogue|median')&(b.h==5)].round(3).to_string())
