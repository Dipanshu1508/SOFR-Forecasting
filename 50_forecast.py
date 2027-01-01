"""Today's forecast, its drivers, what-if responses, and a full walk-forward replay with drivers. Usage: ASOF=YYYY-MM-DD python code/50_forecast.py"""
import importlib.util,json,os,numpy as np,pandas as pd
def L(p,n): s=importlib.util.spec_from_file_location(n,p); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); return m
e=L('code/40_evaluate.py','e'); m=e.L()
GROUP=[('Treasury issuance and settlements',('net_settle','coupon_settle','iss_')),('GSE cash week',('D_gse','gse_')),('Month-end, quarter-end and turn',('D_me','D_pre_me','D_post','D_qe','D_pre_qe','D_post_qe','D_ye','D_e','D_s','L_me','L_post','L_qe','L_pre_me')),('Tax dates and tax receipts',('D_tax','L_tax','tax_')),('Mid-month coupon date',('D_mid','L_mid')),('Weekday or long weekend',('D_dow','D_long','D_bill')),('Same day in recent months',('ana_',)),('GC, bilateral and tri-party repo',('gcf','dvp','tri','tgcr')),('SOFR percentiles and volume',('sofr_','vol_')),('Recent SOFR spread returning to normal',('spr_',)),('Standing repo and ON RRP',('srf','rrp')),('Reserves and Fed balance sheet',('reserves','fed_','foreign')),('Treasury cash balance',('tga',)),('Bills, VIX and dealer positions',('bill','vix','dealer')),('Fed meeting or rate change',('fomc','regime'))]
def grp(c):
    for g,p in GROUP:
        if c.startswith(p): return g
    raise KeyError(c)
def explain(S,d):
    """Contribution in bp by driver group, relative to an average training day. Ridge: exact. LightGBM: built-in tree contributions."""
    a,b=S.a,S.b; x=a.X(d).fillna(a.med); sc,rg=a.p[0],a.p[1]; ca=pd.DataFrame(sc.transform(x)*rg.coef_,columns=x.columns,index=d.index)
    cb=np.mean([k.predict(d[b.c],pred_contrib=True) for k in b.m],0)*m.scale(d)[:,None]; cb=pd.DataFrame(cb[:,:-1],columns=b.c,index=d.index)
    z=pd.concat([ca/2,cb/2],axis=1); return z.T.groupby([grp(c.replace('_x_vol','')) for c in z.columns]).sum().T
pack=lambda r:json.dumps({g:round(float(v),2) for g,v in r.sort_values(key=abs,ascending=False).items() if abs(v)>=.05})
def one(h):
    M,ALL=m.load(); A=M[(M.h==h)&M.spr_last.notna()&M.ana_diff.notna()]; t=A['T'].max(); x=A[A['T']==t].copy(); known=x.last_value_date.iloc[0]
    E=A[(A.D>=e.WARM)&(A.D<=known)&A.y.notna()].copy(); P=[]; X=[]
    for i in range(0,len(E),10):
        b=E.iloc[i:i+10]; S=e.Sys2(m,ALL).fit(A[(A.D<=b.last_value_date.iloc[0])&A.y.notna()]); P.append(pd.Series(S.predict(b),index=b.index)); X.append(explain(S,b).apply(pack,axis=1))
    E['pred']=pd.concat(P); E['drivers']=pd.concat(X)
    S=e.Sys2(m,ALL).fit(A[(A.D<=known)&A.y.notna()]); x['pred']=S.predict(x); x['drivers']=explain(S,x).apply(pack,axis=1); w={}
    for q in (-50,-25,25,50):     # extra net coupon supply settling on the target day, $bn
        z=x.copy()
        for c in ('net_settle_D','net_settle_cum','coupon_settle_D','iss_coupons_D','iss_coupons_since'): z[c]=z[c]+q
        for c in ('iss_peak','iss_after_drain'): z[c]=(max if c=='iss_peak' else min)(float(x[c].iloc[0]),float(x.net_settle_D.iloc[0])+q)
        w[q]=round(float(S.predict(z)[0]-x.pred.iloc[0]),2)
    Z=e.ranges(pd.concat([E,x])); ms=(E.y-E.spr_last-E.pred); D=E.D.values      # past misses; positive = model too low
    Z['corr']=[.3*ms[D<=l].tail(40).mean() if (D<=l).sum()>=10 else 0.0 for l in Z.last_value_date.values]; return Z,w
def fmt(Z):
    f=lambda c:((Z[c]+Z.spr_last)/100+Z.iorb_assumed).round(4); return pd.DataFrame({'made_for':Z['T'].dt.strftime('%Y-%m-%d'),'h':Z.h,'d':Z.D.dt.strftime('%Y-%m-%d'),'f':f('pred'),'alt':(f('pred')+Z['corr']/100).round(4),'lo':f('lo'),'hi':f('hi'),'p':Z.p_spike.round(3),'iorb':Z.iorb_assumed,'last':Z.spr_last,'last_date':pd.to_datetime(Z.last_value_date).dt.strftime('%Y-%m-%d'),'actual':Z.sofr,'gse':((Z.gse_in==1)|(Z.gse_out==1)).astype(int),'me':Z.D_me.astype(int),'mid':Z.D_mid.astype(int),'tax':Z.D_tax.astype(int),'supply':Z.net_settle_D.round(1),'drivers':Z.drivers})
if __name__=='__main__':
    R=[];W={}
    for h in (1,5): Z,W[h]=one(h); R.append(fmt(Z))
    R=pd.concat(R); t=R.made_for.max(); now=R[R.made_for==t]; R[(R.made_for!=t)&R.lo.notna()].to_csv('data/replay.csv',index=False)
    on=json.load(open('data/learning.json'))['active'] if os.path.exists('data/learning.json') else {}
    now=now.copy(); now['base']=now.f; now['learning']=[bool(on.get(str(h))) for h in now.h]; sh=np.where(now.learning,now.alt-now.base,0.0)
    for c in ('f','lo','hi'): now[c]=(now[c]+sh).round(4)
    out=dict(made_for=t,model=e.VERSION,forecasts=[{**r,'drivers':json.loads(r['drivers'])} for r in json.loads(now.drop(columns='actual').to_json(orient='records'))],supply_whatif=W); json.dump(out,open('data/latest.json','w'),indent=1)
    print(now[['made_for','h','d','f','alt','lo','hi','p']].to_string()); print('supply what-if (bp):',W)
