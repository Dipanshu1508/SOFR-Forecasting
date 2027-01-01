"""Development data only. NOT usable at 07:00 with today's sources: measures the value of information we lack.
gc: yesterday's GC (OFR GCF used as an imperfect stand-in for the DTCC index, which is posted about 15:30 the same day). sofr: forecast after 08:00, when yesterday's SOFR is out."""
import importlib.util,json,numpy as np,pandas as pd
from joblib import Parallel,delayed
def L(p,n): s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
def run(h,k):
    e=L('code/40_evaluate.py','e'); m=e.L(); M,ALL=m.load(); M=M[M.D<m.HO]; I=pd.read_csv('raw/fred_IORB.csv',parse_dates=[0]).set_index('observation_date').IORB
    s=pd.Series({pd.Timestamp(x['effectiveDate']):x['percentRate'] for x in json.load(open('raw/sofr.json'))['refRates']}).sort_index(); O=json.load(open('raw/ofr_repo.json'))['timeseries']; g=pd.Series({pd.Timestamp(a):b for a,b in O['REPO-GCF_AR_T-P']['timeseries']['aggregation']}).dropna()
    T=pd.DatetimeIndex(sorted(s.index)); prev=dict(zip(T[1:],T[:-1])); p=M['T'].map(prev); f=lambda q:(p.map(q)-p.map(I))*100
    M['gc_y']=f(g)-M.spr_last; M['gc_move']=(p.map(g)-M.last_value_date.map(g))*100-(p.map(I)-M.last_value_date.map(I))*100; M['sofr_y']=f(s)-M.spr_last; X={'base':[],'gc':['gc_y','gc_move'],'sofr':['sofr_y'],'both':['gc_y','gc_move','sofr_y']}[k]
    E=m.walk(M,h,lambda:e.Sys(m,ALL+X,X),m.START,m.HO-pd.Timedelta(days=1)); r=E.pred-E.dy; return dict(h=h,information={'base':'7:00 a.m. system as built','gc':"+ yesterday's GC rate",'sofr':"+ yesterday's SOFR (forecast after 8:00)",'both':'+ both'}[k],n=len(E),MAE=r.abs().mean(),RMSE=(r**2).mean()**.5,MAE_month_end=r[E.D_me==1].abs().mean(),MAE_spike=r[E.dy>5].abs().mean())
R=pd.DataFrame(Parallel(2)(delayed(run)(h,k) for h in(1,5) for k in('base','gc','sofr','both'))); R.to_csv('data/what_if_information.csv',index=False); print(R.round(2).to_string())
