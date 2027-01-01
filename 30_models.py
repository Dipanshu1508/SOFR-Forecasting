"""Models and walk-forward engine. Target: dy = spread(D) - last published spread, in bp."""
import numpy as np,pandas as pd,warnings; warnings.filterwarnings('ignore')
import lightgbm as lgb
from sklearn.linear_model import RidgeCV,Ridge,LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
HO=pd.Timestamp('2026-06-24'); HOEND=pd.Timestamp('2026-12-23'); START=pd.Timestamp('2024-07-01')
SMALL=['spr_last','spr_gap_ma5','spr_gap_ma20','spr_chg1','spr_std20','ana_D','ana_L','ana_diff','D_me','D_pre_me','D_post1','D_post2','D_post3','D_qe','D_post_qe','D_mid','D_mid_after','D_tax','D_tax_after','D_gse','D_dow_mon','D_dow_fri','L_me','L_post1','L_qe','L_mid','L_pre_me','net_settle_D','net_settle_cum','coupon_settle_D','net_settle_L','gcf_minus_sofr','dvp_minus_sofr','tgcr_gap','sofr_p75_gap','sofr_p99_gap','effr_spr','srf_last','rrp_chg5','tga_chg5','reserves_chg4w','bill4w_spr','regime_known_change']
def load():
    M=pd.read_csv('data/model_table.csv',parse_dates=['T','D','last_value_date']); drop={'T','D','h','last_value_date','sofr','y','dy','iorb_assumed','iorb_actual'}
    return M,[c for c in M if c not in drop]
def w(T,half): return np.ones(len(T)) if not half else .5**((T.max()-T).dt.days.values/half)
def scale(d): return d.spr_std60.clip(1,None).values
class RidgeM:
    def __init__(s,cols,half=None,norm=False,interact=False,clip=None): s.c,s.h,s.n,s.i,s.clip=cols,half,norm,interact,clip
    def X(s,d):
        x=d[s.c].copy()
        if s.i:
            v=d.spr_std60.clip(1,None)
            for c in ['D_me','D_post1','D_post2','D_mid','D_qe','D_tax','net_settle_D','net_settle_cum','ana_diff','L_me','L_post1']: x[c+'_x_vol']=d[c]*v
        return x
    def fit(s,d):
        y=d.dy.values/(scale(d) if s.n else 1)
        if s.clip: y=np.clip(y,*np.quantile(y,[1-s.clip,s.clip]))
        x=s.X(d); s.med=x.median(); s.p=make_pipeline(StandardScaler(),RidgeCV(alphas=np.logspace(0,3.5,15))); s.p.fit(x.fillna(s.med),y,ridgecv__sample_weight=w(d['T'],s.h)); return s
    def predict(s,d): return s.p.predict(s.X(d).fillna(s.med))*(scale(d) if s.n else 1)
class LGB:
    def __init__(s,cols,half=None,obj='huber',norm=False,seeds=3,**k): s.c,s.h,s.o,s.n,s.sd,s.k=cols,half,obj,norm,seeds,k
    def fit(s,d):
        y=d.dy.values/(scale(d) if s.n else 1); P=dict(n_estimators=250,learning_rate=.03,num_leaves=8,min_child_samples=25,subsample=.8,subsample_freq=1,colsample_bytree=.5,reg_lambda=5,verbose=-1,n_jobs=1); P.update(s.k)
        s.m=[lgb.LGBMRegressor(objective=s.o,random_state=r,**P).fit(d[s.c],y,sample_weight=w(d['T'],s.h)) for r in range(s.sd)]; return s
    def predict(s,d): return np.mean([m.predict(d[s.c]) for m in s.m],0)*(scale(d) if s.n else 1)
def walk(M,h,make,lo,hi,step=10):
    """Refit every `step` forecast days. Training rows need a target already published at 07:00 on the first day of the block: D <= last_value_date."""
    A=M[(M.h==h)&M.spr_last.notna()&M.ana_diff.notna()]; E=A[(A.D>=lo)&(A.D<=hi)&A.y.notna()]; out=pd.Series(index=E.index,dtype=float)
    for i in range(0,len(E),step):
        b=E.iloc[i:i+step]; tr=A[(A.D<=b.last_value_date.iloc[0])&A.y.notna()]
        out[b.index]=make().fit(tr).predict(b)
    return E.assign(pred=out)
def daytype(E):
    me=(E.D_me==1)|(E.D_qe==1); return np.where(me,'month/quarter-end','normal')
def met(e): e=np.asarray(e,float); return dict(n=len(e),MAE=np.abs(e).mean(),RMSE=np.sqrt((e**2).mean()),bias=e.mean())
