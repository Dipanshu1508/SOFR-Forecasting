"""Do richer GSE-week and issuance signals help? Decided on development data only. The later period was already opened once, so its figures are shown for information and are no longer an untouched test."""
import importlib.util,numpy as np,pandas as pd
from joblib import Parallel,delayed
def L(): s=importlib.util.spec_from_file_location('e','code/40_evaluate.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
V={'before':(0,0),'+ GSE':(1,0),'+ issuance':(0,1),'+ both':(1,1)}
def run(h,k):
    e=L(); m=e.L(); M,ALL=m.load(); g,i=V[k]; G=[c for c in ALL if c.startswith('gse_')]; I=[c for c in ALL if c.startswith('iss_')]; base=[c for c in ALL if c not in G+I]; X=(G if g else [])+(I if i else [])
    if g: base=[c for c in base if c!='D_gse']; m.SMALL=[c for c in m.SMALL if c!='D_gse']
    E=m.walk(M,h,lambda:e.Sys(m,base+X,X),e.WARM,m.HOEND); E['e']=E.pred-E.dy; D=E[(E.D>=m.START)&(E.D<m.HO)]; H=E[E.D>=m.HO]; gw=lambda z:z[(z.gse_in==1)|(z.gse_out==1)]; iw=lambda z:z[z.iss_peak>=40]
    f=lambda z:round(z.e.abs().mean(),3); return dict(h=h,version=k,dev=f(D),dev_rmse=round((D.e**2).mean()**.5,3),dev_gse=f(gw(D)),dev_heavy_supply=f(iw(D)),dev_month_end=f(D[D.D_me==1]),later=f(H),later_gse=f(gw(H)),later_heavy_supply=f(iw(H)),n_gse=len(gw(D)),n_heavy=len(iw(D)))
R=pd.DataFrame(Parallel(2)(delayed(run)(h,k) for h in(1,5) for k in V)); R.to_csv('data/priority_test.csv',index=False); print(R.to_string())
