"""Frozen system: average of ridge (with volatility interactions) and LightGBM (volatility-scaled target).
python code/40_evaluate.py dev      -> development results only
python code/40_evaluate.py holdout  -> opens the hold-out (24 Jun - 23 Dec 2026). Refuses to run twice."""
import importlib.util,sys,os,json,numpy as np,pandas as pd,datetime as dt
from joblib import Parallel,delayed
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
def L():
    s=importlib.util.spec_from_file_location('m','code/30_models.py'); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
DROP=lambda c:c.startswith('effr')     # removed by the development ablation
WARM=pd.Timestamp('2024-01-02')
class Sys:
    def __init__(s,m,ALL,extra=()): s.a=m.RidgeM([c for c in m.SMALL if not DROP(c)]+list(extra),interact=True); s.b=m.LGB([c for c in ALL if not DROP(c)],norm=True)
    def fit(s,d): s.a.fit(d); s.b.fit(d); return s
    def predict(s,d): return (s.a.predict(d)+s.b.predict(d))/2
VERSION='2.1'
class Sys2(Sys):
    '''Version 2: version 1 plus the GSE cash cycle and detailed issuance signals (chosen on development data, code/33_priority_test.py).'''
    def __init__(s,m,ALL):
        X=[c for c in ALL if c.startswith(('gse_','iss_'))]; s.a=m.RidgeM([c for c in m.SMALL if not DROP(c) and c!='D_gse']+X,interact=True); s.b=m.LGB([c for c in ALL if not DROP(c) and c!='D_gse'],norm=True)
def job(h,hi,step=10):
    m=L(); M,ALL=m.load(); ALL=[c for c in ALL if not c.startswith(('gse_','iss_'))]; return m.walk(M[M.D<=hi],h,lambda:Sys(m,ALL),WARM,hi,step)
def ev(E): return ((E.D_me==1)|(E.D_post1==1)|(E.D_mid==1)|(E.D_post2==1)).astype(int).values
def ranges(E,minn=60):
    """10-90% range and P(rise>5bp) from past out-of-sample errors, scaled by recent spread volatility; event days weighted toward past event-day errors."""
    E=E.sort_values('D').copy(); sc=E.spr_std60.clip(1,None).values; r=((E.y-E.spr_last-E.pred).values)/sc; g=ev(E); D=E.D.values; Lv=E.last_value_date.values; lo=[];hi=[];ps=[]
    for i in range(len(E)):
        k=np.flatnonzero(D<=Lv[i])
        if len(k)<minn: lo.append(np.nan);hi.append(np.nan);ps.append(np.nan);continue
        wt=np.where(g[k]==g[i],3.0,1.0); o=np.argsort(r[k]); x=r[k][o]; cw=np.cumsum(wt[o])/wt.sum(); q=lambda a:x[np.searchsorted(cw,a)]
        p=E.pred.values[i]; lo.append(p+q(.1)*sc[i]); hi.append(p+q(.9)*sc[i]); ps.append((wt*((p+r[k]*sc[i])>5)).sum()/wt.sum())
    E['lo'],E['hi'],E['p_spike']=lo,hi,ps; return E
def wright(E,h):
    W=pd.read_csv('data/wrightson_table_all_rows.csv',parse_dates=['report_date','target_date']); f0=W[W.report_date==W.target_date].set_index('report_date').fed_funds
    W['wri_iorb_chg']=((W.fed_funds-W.report_date.map(f0))/.25).round()*.25; W=W[(W.bdays_ahead==h)&(W.sofr_red==True)&W.target_is_sofr_day.astype(bool)]
    j=E.merge(W[['report_date','target_date','sofr','wri_iorb_chg']].rename(columns={'sofr':'wri_level'}),left_on=['T','D'],right_on=['report_date','target_date'],how='left'); j.index=E.index
    j['wri_dy']=(j.wri_level-j.iorb_assumed-j.wri_iorb_chg)*100-j.spr_last; return j
def correct(E):
    """Correct Wrightson's error with a small ridge on past reports only (at least 12)."""
    W=E[E.wri_dy.notna()&E.y.notna()].sort_values('T'); c=pd.Series(np.nan,index=E.index); F=['gap','spr_std20','net_settle_cum','ana_diff']
    W=W.assign(gap=W.pred-W.wri_dy); 
    for i,x in W.iterrows():
        t=W[W.D<=x.last_value_date]
        if len(t)>=12: p=make_pipeline(StandardScaler(),Ridge(alpha=10)).fit(t[F],t.dy-t.wri_dy); c[i]=x.wri_dy+p.predict(W.loc[[i],F])[0]
    return c
def table(E,cols,h,period,m):
    out=[]; me=(E.D_me==1); sp=(E.dy>5); fx=(E.iorb_actual!=E.iorb_assumed)
    for grp,k in {'all days':me|True,'normal days':~me&~sp,'month/quarter-end':me,'quarter-end only':E.D_qe==1,'spike days (rise >5bp)':sp}.items():
        for n,c in cols.items():
            z=E[k&E[c].notna()]
            if not len(z): continue
            e=z[c]-z.dy; el=((z[c]+z.spr_last)/100+z.iorb_assumed+(z.wri_iorb_chg if c=='wri_dy' else 0)-z.sofr)*100
            out.append(dict(period=period,h=h,group=grp,model=n,n=len(z),spread_MAE=e.abs().mean(),spread_RMSE=(e**2).mean()**.5,spread_bias=e.mean(),level_MAE=el.abs().mean(),level_RMSE=(el**2).mean()**.5,level_bias=el.mean(),n_policy_change=int(fx[z.index].sum())))
    return pd.DataFrame(out)
def boot(E,a,b,seed=0,B=4000,bl=10):
    d=((E[a]-E.dy).abs()-(E[b]-E.dy).abs()).values; n=len(d); r=np.random.default_rng(seed); k=int(np.ceil(n/bl)); s=r.integers(0,n-bl+1,(B,k)); x=np.array([np.concatenate([d[i:i+bl] for i in q])[:n].mean() for q in s]); return d.mean(),*np.quantile(x,[.025,.975])
def main(phase):
    m=L(); hi=m.HO-pd.Timedelta(days=1) if phase=='dev' else m.HOEND; lock='data/HOLDOUT_OPENED.json'
    if phase=='holdout':
        assert not os.path.exists(lock),'hold-out already opened once; results are in data/'; json.dump(dict(opened=str(dt.datetime.now()),design='ridge_interact + lgb_norm, EFFR features removed, 10-day refit, expanding window'),open(lock,'w'))
    P=Parallel(2)(delayed(job)(h,hi) for h in(1,5)); T=[];Q=[];S=[];K=[]
    for h,E in zip((1,5),P):
        E=ranges(E); E=wright(E,h); E['corr']=correct(E); E['zero']=0.0; E['med20']=E.spr_med20-E.spr_last; E['avgW']=(E.pred+E.wri_dy)/2; E['h']=h; K.append(E)
        sets={'development':E[(E.D>=m.START)&(E.D<m.HO)]}
        if phase=='holdout': sets['HOLD-OUT']=E[E.D>=m.HO]
        for per,z in sets.items():
            T.append(table(z,{'Our system':'pred','Last spread':'zero','20-day median':'med20'},h,per,m)); w=z[z.wri_dy.notna()]; w0=E[E.wri_dy.notna()&(E.D<m.HO)] if per=='development' else w
            tw=table(w0,{'Our system':'pred','Last spread':'zero','20-day median':'med20','Wrightson':'wri_dy','Average of ours and Wrightson':'avgW'},h,per+' - Wrightson report days',m); T.append(tw[tw.group=='all days'])
            wc=w0[w0['corr'].notna()]; tc=table(wc,{'Our system':'pred','Wrightson':'wri_dy','Corrected Wrightson':'corr'},h,per+' - corrected-Wrightson days',m); T.append(tc[tc.group=='all days'] if len(tc) else tc)
            for b in('zero','med20'): d=boot(z,'pred',b); S.append(dict(period=per,h=h,versus={'zero':'last spread','med20':'20-day median'}[b],MAE_difference=d[0],ci_low=d[1],ci_high=d[2]))
            v=z[z.lo.notna()]; sp=(v.dy>5).astype(int); past=E[E.D<z.D.min()]; base=(past.dy>5).mean() if len(past) else np.nan; cov=((v.dy>=v.lo-1e-9)&(v.dy<=v.hi+1e-9)); me=v.D_me==1
            from sklearn.metrics import roc_auc_score
            Q.append(dict(period=per,h=h,n=len(v),coverage_10_90=cov.mean(),coverage_month_end=cov[me].mean(),avg_width=(v.hi-v.lo).mean(),below=(v.dy<v.lo).mean(),above=(v.dy>v.hi).mean(),spikes=int(sp.sum()),brier=((v.p_spike-sp)**2).mean(),brier_base_rate=((base-sp)**2).mean(),auc=roc_auc_score(sp,v.p_spike) if 0<sp.sum()<len(sp) else np.nan,spikes_flagged_30pct=int((v.p_spike[sp==1]>=.3).sum()),alarms_30pct=int((v.p_spike>=.3).sum())))
    T=pd.concat(T); x='' if phase=='holdout' else '_dev'; T.to_csv(f'data/results_table{x}.csv',index=False); pd.DataFrame(Q).to_csv(f'data/results_ranges_spikes{x}.csv',index=False); pd.DataFrame(S).to_csv(f'data/results_significance{x}.csv',index=False)
    pd.concat(K)[['T','D','h','last_value_date','iorb_assumed','iorb_actual','sofr','y','spr_last','dy','pred','lo','hi','p_spike','med20','wri_level','wri_dy','corr','avgW','D_me','D_qe','spr_std60']].to_csv(f'data/oos_forecasts{x}.csv',index=False)
    pd.set_option('display.width',230); print(T.round(2).to_string()); print(pd.DataFrame(Q).round(3).T.to_string()); print(pd.DataFrame(S).round(2).to_string())
if __name__=='__main__': main(sys.argv[1])
