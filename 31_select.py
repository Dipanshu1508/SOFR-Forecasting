"""Model choice on development data only (target dates before 24 Jun 2026)."""
import importlib.util,numpy as np,pandas as pd,json
s=importlib.util.spec_from_file_location('m','code/30_models.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m)
M,ALL=m.load(); M=M[M.D<m.HO]; 
cand={'ridge':lambda:m.RidgeM(m.SMALL),'ridge_all':lambda:m.RidgeM(ALL),'ridge_recent':lambda:m.RidgeM(m.SMALL,half=365),'ridge_norm':lambda:m.RidgeM(m.SMALL,norm=True),'ridge_norm_all':lambda:m.RidgeM(ALL,norm=True),'ridge_interact':lambda:m.RidgeM(m.SMALL,interact=True),
'lgb_all':lambda:m.LGB(ALL),'lgb_small':lambda:m.LGB(m.SMALL),'lgb_norm':lambda:m.LGB(ALL,norm=True),'lgb_l1':lambda:m.LGB(ALL,obj='l1'),'lgb_l2':lambda:m.LGB(ALL,obj='l2')}
res=[];P={}
for h in (1,5):
    for n,f in cand.items():
        E=m.walk(M,h,f,m.START,m.HO-pd.Timedelta(days=1)); P[(h,n)]=E.pred; e=E.pred-E.dy; k=(E.D_me==1); sp=E.dy>5
        res.append(dict(h=h,model=n,n=len(E),MAE=e.abs().mean(),RMSE=(e**2).mean()**.5,bias=e.mean(),MAE_me=e[k].abs().mean(),MAE_spike=e[sp].abs().mean())); print(h,n,{a:round(b,3) for a,b in list(res[-1].items())[2:]},flush=True)
    b=E; ms=b.ana_diff
    for n,p in {'BENCH last spread':0*b.dy,'last+analogue':ms,'half analogue':.5*ms,'ridge+lgb avg':(P[(h,'ridge_norm')]+P[(h,'lgb_norm')])/2,'avg4':(P[(h,'ridge')]+P[(h,'ridge_norm')]+P[(h,'lgb_all')]+P[(h,'lgb_norm')])/4,'20d median':b.spr_med20-b.spr_last}.items():
        e=p-b.dy; P[(h,n)]=p; k=(b.D_me==1); sp=b.dy>5; res.append(dict(h=h,model=n,n=len(b),MAE=e.abs().mean(),RMSE=(e**2).mean()**.5,bias=e.mean(),MAE_me=e[k].abs().mean(),MAE_spike=e[sp].abs().mean())); print(h,n,{a:round(q,3) for a,q in list(res[-1].items())[2:]})
pd.DataFrame(res).to_csv('data/dev_selection.csv',index=False)
