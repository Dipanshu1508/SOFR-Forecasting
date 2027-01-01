"""Point-in-time feature table. Forecast is made at 07:00 ET on business day T for value dates D=T+1 and D=T+5.
Every input is indexed by the first forecast day on which it was public (see LAG notes).  Writes data/model_table.csv, data/feature_catalogue.csv"""
import json,sys,os,numpy as np,pandas as pd,datetime as dt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from busdays import is_bd
ASOF=pd.Timestamp(os.environ.get('ASOF') or pd.Timestamp.now(tz='America/New_York').date()); LAST=ASOF+pd.Timedelta(days=60)
R='raw/'; DAYS=pd.DatetimeIndex([d for d in pd.date_range('2023-05-01',LAST) if is_bd(d.date())]); POS=pd.Series(range(len(DAYS)),index=DAYS)
def nxt(d):                                   # first business day on/after d
    i=DAYS.searchsorted(pd.Timestamp(d)); return i
def asof(s,lag):
    """Value known on day T when an observation dated d is first usable `lag` business days after d."""
    s=s.dropna().sort_index(); i=np.array([nxt(d) for d in s.index])+lag
    x=pd.Series(s.values,index=i).groupby(level=0).last(); return x.reindex(range(len(DAYS))).ffill(limit=12).set_axis(DAYS)
def rate(n,f='percentRate'): return pd.Series({pd.Timestamp(x['effectiveDate']):x.get(f) for x in json.load(open(R+n+'.json'))['refRates']}).astype(float).sort_index()
def fred(n): x=pd.read_csv(f'{R}fred_{n}.csv',parse_dates=[0]).set_index('observation_date')[n]; return pd.to_numeric(x,errors='coerce').dropna()
O=json.load(open(R+'ofr_repo.json'))['timeseries']
def ofr(k): return pd.Series({pd.Timestamp(a):b for a,b in O[k]['timeseries']['aggregation']}).dropna().astype(float)
iorb=fred('IORB').reindex(pd.date_range('2023-05-01',LAST)).ffill()   # after last date: assumed unchanged
sofr=rate('sofr'); sofr=sofr[sofr.index.isin(DAYS)]; spr=((sofr-iorb.reindex(sofr.index))*100).round(1)
bp=lambda s:(s-iorb.reindex(s.index))*100
X=pd.DataFrame(index=DAYS); cat=[]
def add(n,s,src,lag): X[n]=s; cat.append((n,src,lag))
# ---- SOFR and its components: value date d is published 08:00 ET on d+1, so at 07:00 on T the latest is T-2 (lag 2)
L='published 08:00 next day; newest value T-2'
S=spr.reindex(DAYS)
def lag_stat(f): return asof(f(spr).dropna(),2)
add('spr_last',lag_stat(lambda s:s),'NY Fed SOFR',L)
for k in (1,2,4): add(f'spr_chg{k}',lag_stat(lambda s:s.diff(k)),'NY Fed SOFR',L)
for k in (5,10,20,60): add(f'spr_gap_ma{k}',lag_stat(lambda s:s-s.rolling(k,min_periods=min(k,15)).mean()),'NY Fed SOFR',L)
add('spr_med20',lag_stat(lambda s:s.rolling(20,min_periods=10).median()),'NY Fed SOFR',L)
add('spr_std20',lag_stat(lambda s:s.rolling(20,min_periods=10).std()),'NY Fed SOFR',L); add('spr_std60',lag_stat(lambda s:s.rolling(60,min_periods=15).std()),'NY Fed SOFR',L)
add('spr_trend60',lag_stat(lambda s:s.rolling(10,min_periods=5).median()-s.rolling(60,min_periods=15).median()),'NY Fed SOFR',L)
for a,b in [('p1','percentPercentile1'),('p25','percentPercentile25'),('p75','percentPercentile75'),('p99','percentPercentile99')]: add('sofr_'+a+'_gap',asof((rate('sofr',b)-rate('sofr'))*100,2),'NY Fed SOFR percentiles',L)
v=rate('sofr','volumeInBillions'); add('vol_gap20',asof(np.log(v/v.rolling(20,min_periods=8).mean())*100,2),'NY Fed SOFR volume',L)
add('tgcr_gap',asof((rate('tgcr')-rate('sofr'))*100,2),'NY Fed TGCR',L); add('tgcr_vol_gap20',asof(np.log(rate('tgcr','volumeInBillions')/rate('tgcr','volumeInBillions').rolling(20,min_periods=8).mean())*100,2),'NY Fed TGCR volume',L)
add('effr_spr',asof(bp(rate('effr')),2),'NY Fed EFFR','published 09:00 next day; T-2'); add('effr_p99_gap',asof((rate('effr','percentPercentile99')-rate('effr'))*100,2),'NY Fed EFFR','T-2'); add('effr_vol',asof(rate('effr','volumeInBillions'),2),'NY Fed EFFR volume','T-2')
# ---- GC and bilateral repo from OFR: cleared repo out 15:00 on d+1 (lag 2); tri-party one day later (lag 3)
gcf=ofr('REPO-GCF_AR_T-P'); dvp=ofr('REPO-DVP_AR_OO-P'); tri=ofr('REPO-TRI_AR_T-P')
add('gcf_minus_sofr',asof(((gcf-sofr)*100).dropna(),2),'OFR GCF Treasury (GC) rate','15:00 next day; T-2'); add('gcf_minus_sofr_ma5',asof(((gcf-sofr)*100).dropna().rolling(5).mean(),2),'OFR GCF Treasury (GC) rate','T-2')
add('gcf_agency_gap',asof(((ofr('REPO-GCF_AR_AG-P')-gcf)*100).dropna(),2),'OFR GCF agency minus Treasury','T-2')
add('dvp_minus_sofr',asof(((dvp-sofr)*100).dropna(),2),'OFR cleared bilateral (DVP) rate','T-2'); q=ofr('REPO-DVP_TV_OO-P'); add('dvp_vol_gap20',asof(np.log(q/q.rolling(20,min_periods=8).mean())*100,2),'OFR DVP volume','T-2')
q=ofr('REPO-GCF_TV_T-P'); add('gcf_vol_gap20',asof(np.log(q/q.rolling(20,min_periods=8).mean())*100,2),'OFR GCF volume','T-2'); add('tri_minus_sofr',asof(((tri-sofr)*100).dropna(),3),'OFR tri-party Treasury rate','two-day lag; T-3')
# ---- Fed facilities: results same afternoon (lag 1). The 08:15 standing repo on T is after the cutoff and is excluded.
ops=json.load(open(R+'repo_ops.json'))['repo']['operations']; srf=pd.Series(0.0,index=DAYS[DAYS<ASOF])
for o in ops:
    d=pd.Timestamp(o['operationDate'])
    if d in srf.index and o['term']=='Overnight': srf[d]+=float(o.get('totalAmtAccepted') or 0)/1e9
add('srf_last',asof(np.log1p(srf),1),'NY Fed standing repo take-up','same day; T-1'); add('srf_max5',asof(np.log1p(srf.rolling(5,min_periods=1).max()),1),'NY Fed standing repo take-up','T-1')
rr=pd.Series({pd.Timestamp(o['operationDate']):float(o.get('totalAmtAccepted') or 0)/1e9 for o in json.load(open(R+'rrp_ops.json'))['repo']['operations'] if (o.get('totalAmtAccepted') or 0)>0}).sort_index()
add('rrp_log',asof(np.log1p(rr),1),'NY Fed ON RRP take-up','same day; T-1'); add('rrp_chg5',asof(np.log1p(rr).diff(5),1),'NY Fed ON RRP take-up','T-1')
add('rrp_rate_gap',asof((iorb.reindex(fred('RRPONTSYAWARD').index)-fred('RRPONTSYAWARD'))*100,1),'ON RRP rate setting','announced the day before')
# ---- balance sheet: Wednesday data, out Thursday 16:30, sometimes later at holidays -> 3 business days
for n,k in [('reserves','WRBWFRBL'),('tga_wk','WDTGAL'),('foreign_rrp','WLRRAFOIAL'),('fed_assets','WALCL')]:
    f=fred(k)/1e6; 
    if n!='tga_wk': add(n+'_tn',asof(f,3),f'H.4.1 {k}','Thursday 16:30; 3 business days after Wednesday'); 
    if n in('reserves','fed_assets'): add(n+'_chg4w',asof(f.diff(4),3),f'H.4.1 {k}','as above')
t=pd.DataFrame(json.load(open(R+'tga.json'))); t=t[t.account_type.str.contains('Closing')]; tga=pd.Series(pd.to_numeric(t.open_today_bal).values/1e3,index=pd.to_datetime(t.record_date))
add('tga_bn',asof(tga,2),'Daily Treasury Statement','16:00 next day; T-2'); add('tga_chg5',asof(tga.diff(5),2),'Daily Treasury Statement','T-2'); add('tga_chg20',asof(tga.diff(20),2),'Daily Treasury Statement','T-2')
fl=pd.read_csv('data/dts_flows.csv',parse_dates=['date']).set_index('date'); add('tax_receipts5',asof(fl.tax_receipts.rolling(5).sum(),2),'Daily Treasury Statement tax deposits','T-2')
pdp=pd.Series({pd.Timestamp(x['asofdate']):float(x['value'])/1e3 for x in json.load(open(R+'pd_tsy_pos.json'))['pd']['timeseries'] if x['value'] not in('*','')}); pdp=pdp['2023-02':]
add('dealer_tsy_pos',asof(pdp,8),'NY Fed primary dealer Treasury position','weekly; 8 business days'); add('dealer_pos_chg4w',asof(pdp.diff(4),8),'NY Fed primary dealer Treasury position','8 business days')
for n,k in [('bill4w_spr','DTB4WK'),('bill3m_spr','DTB3')]: add(n,asof(bp(fred(k)),2),f'H.15 {k}','posted next afternoon; T-2')
add('vix',asof(fred('VIXCLS'),2),'CBOE VIX via FRED','T-2')
# ---- Treasury settlement supply for a future date D as known at 07:00 on T
sec=pd.read_csv('data/securities.csv',parse_dates=['announcementDate','issueDate','maturityDate']); sec['bill']=sec.securityType=='Bill'
bym=dict(tuple(sec.groupby('maturityDate')))      # securities maturing on D; public offering amounts, excludes Fed add-ons
by=dict(tuple(sec.groupby('issueDate')))
MATROLL={}
for q in bym:
    if q not in POS.index and DAYS[0]<=q<=DAYS[-1]: MATROLL.setdefault(DAYS[nxt(q)],[]).append(q)
def net(D,T):
    g=by.get(D); a=0.0; cp=0.0; annb=False
    if g is not None:
        k=g[g.announcementDate<T]; a=k.offer.sum(); cp=k[~k.bill].offer.sum(); annb=k.bill.any()
    if not annb and D.dayofweek in (1,3):         # regular bill settlement not announced yet: assume last week's same-weekday size
        for w in (7,14):
            h=by.get(D-pd.Timedelta(days=w)); h=None if h is None else h[h.bill&(h.announcementDate<T)]
            if h is not None and len(h): a+=h.offer.sum(); break
    m=bym.get(D); m=0.0 if m is None else m[(m.announcementDate<T)|m.announcementDate.isna()].offer.sum()
    if D in MATROLL:                               # maturities falling on a non-business day are paid the next business day
        for q in MATROLL[D]:
            z=bym.get(q); m+=0.0 if z is None else z[(z.announcementDate<T)|z.announcementDate.isna()].offer.sum()
    return a-m,cp
FOMC=pd.to_datetime('2023-05-03 2023-06-14 2023-07-26 2023-09-20 2023-11-01 2023-12-13 2024-01-31 2024-03-20 2024-05-01 2024-06-12 2024-07-31 2024-09-18 2024-11-07 2024-12-18 2025-01-29 2025-03-19 2025-05-07 2025-06-18 2025-07-30 2025-09-17 2025-10-29 2025-12-10 2026-01-28 2026-03-18 2026-04-29 2026-06-17 2026-07-29 2026-09-16 2026-10-28 2026-12-09 2027-01-27 2027-03-17 2027-04-28 2027-06-09 2027-07-28 2027-09-15 2027-10-27 2027-11-17 2028-01-26'.split())
DS=pd.Series(DAYS,index=DAYS); mkey=DAYS.to_period('M'); from_start=DS.groupby(mkey).cumcount(); from_end=DS.groupby(mkey).cumcount(ascending=False)
def bd_on_after(y,m,d): return DAYS[nxt(pd.Timestamp(y,m,d))]
TAX=set(); CORP=set(); MID=set()
for y in range(2023,LAST.year+1):
    for m in range(1,13):
        if pd.Timestamp(2023,5,1)<=pd.Timestamp(y,m,15)<=DAYS[-1]:
            MID.add(bd_on_after(y,m,15))
            if m in (1,4,6,9): TAX.add(bd_on_after(y,m,15))
            if m in (3,4,6,9,12): CORP.add(bd_on_after(y,m,15))
AT=TAX|CORP
def cal(D):
    i=POS[D]; e=from_end[D]; s=from_start[D]; q=D.month%3==0; q1=D.month%3==1; g=(DAYS[i+1]-D).days if i+1<len(DAYS) else 1
    td=min([i-POS[x] for x in AT if x<=D] or [99])
    return dict(me=int(e==0),pre_me=int(e in(1,2)),post1=int(s==0),post2=int(s in(1,2)),post3=int(s in(3,4)),qe=int(e==0 and q),pre_qe=int(e in(1,2) and q),post_qe=int(s in(0,1) and q1),ye=int(D.month==12 and e<=1),mid=int(D in MID),mid_after=int(i-max([POS[x] for x in MID if x<=D] or [i-99]) in(1,2)),tax=int(D in AT),tax_after=int(td in(1,2,3)),gse=int(18<=D.day<=24),dow_mon=int(D.dayofweek==0),dow_fri=int(D.dayofweek==4),long_wkend=int(g>=4),bill_day=int(D.dayofweek in(1,3)),e=e,s=s)
C=pd.DataFrame({d:cal(d) for d in DAYS}).T.astype(float)
# ---- GSE cash cycle: servicers remit principal and interest by the 18th (or the business day before); Fannie and Freddie hold the cash, largely in overnight markets, and pay bond holders on the 25th (or next business day)
GIN={};GOUT={}
for m in sorted(set(mkey)):
    a=pd.Timestamp(m.year,m.month,18); a=DAYS[max(0,DAYS.searchsorted(a,side='right')-1)]; b=pd.Timestamp(m.year,m.month,25)
    if b<=DAYS[-1]: GIN[m]=POS[a]; GOUT[m]=int(nxt(b))
def gse(p):
    m=mkey[p]; i,o=GIN.get(m,10**6),GOUT.get(m,10**6)
    return dict(in_=int(i<=p<o),first=int(p==i),last=int(p==o-1),out=int(p==o),out2=int(p in(o+1,o+2)),pre=int(p in(i-1,i-2)),day=(p-i+1) if i<=p<o else 0)
_sp=S.values
def gse_effect(last):
    # average spread inside the window minus the 5 days before it, last 3 completed windows known by position `last`
    r=[]
    for m in GIN:
        i,o=GIN[m],GOUT.get(m,10**6)
        if o-1<=last and i>=5: r.append(np.nanmean(_sp[i:o])-np.nanmean(_sp[i-5:i]))
    return np.mean(r[-3:]) if r else 0.0
def split(D,T):
    # net new cash by type for settlement day D as known at 07:00 on T
    n,cp=net(D,T); mm=[D]+MATROLL.get(D,[]); mc=0.0
    for q in mm:
        z=bym.get(q)
        if z is not None: z=z[((z.announcementDate<T)|z.announcementDate.isna())&~z.bill]; mc+=z.offer.sum()
    return n-(cp-mc),cp-mc
# seasonal analogue: how far the spread sat from its trailing median on the same day-of-month position in recent months
exc=(S-S.rolling(20,min_periods=8).median().shift(1)); slot=pd.Series(np.where(from_end<=10,-1-from_end,from_start),index=DAYS); qmon=pd.Series(DAYS.month%3==0,index=DAYS); qst=pd.Series(DAYS.month%3==1,index=DAYS)
exv,slv=exc.values,slot.values
def analog(D,lastpos):
    p=POS[D]; k=slv[p]; c=np.flatnonzero((slv[:lastpos+1]==k)&~np.isnan(exv[:lastpos+1])); 
    if len(c)==0: return np.nan,np.nan
    m=exv[c[-3:]].mean(); isq=(k<0 and k>=-3 and qmon.iloc[p]) or (0<=k<=2 and qst.iloc[p])
    if isq:
        f=qmon.values if k<0 else qst.values; cq=c[f[c]]; mq=exv[cq[-3:]].mean() if len(cq) else m
    else: mq=m
    return m,mq
rows=[]
for h in (1,5):
    for i,T in enumerate(DAYS):
        if T<pd.Timestamp('2023-07-03') or T>ASOF or i+h>=len(DAYS): continue
        D=DAYS[i+h]; Lq=DAYS[i-2]; r=dict(T=T,D=D,h=h,last_value_date=Lq,iorb_assumed=iorb[T],iorb_actual=iorb[D],sofr=sofr.get(D,np.nan),y=spr.get(D,np.nan))
        r['regime_known_change']=(iorb[T]-iorb[Lq])*100
        c=C.loc[D]; r.update({'D_'+k:c[k] for k in C.columns}); l=C.loc[Lq]; r.update({'L_'+k:l[k] for k in ['me','post1','post2','qe','mid','tax','pre_me']})
        n,cp=net(D,T); r['net_settle_D']=n; r['coupon_settle_D']=cp; ns=[net(DAYS[j],T)[0] for j in range(i-1,i+h+1)]; r['net_settle_cum']=sum(ns); r['net_settle_prev']=ns[-2]
        r['net_settle_L']=net(Lq,T)[0]; a,b=analog(D,i-2); a2,b2=analog(Lq,i-2); r['ana_D']=b; r['ana_D_m']=a; r['ana_L']=b2; r['ana_diff']=b-b2
        lp=i-2; g,gl=gse(i+h),gse(lp); r.update({'gse_'+k.strip('_'):g[k] for k in g}); r['gse_L_in']=gl['in_']; r['gse_L_out']=gl['out']; ge=gse_effect(lp); r['gse_effect']=ge; r['gse_expected_move']=ge*(g['in_']-gl['in_'])
        sb,sc=split(D,T); f=[split(DAYS[j],T) for j in range(lp+1,i+h+1)]; past=[split(DAYS[j],T) for j in range(max(0,lp-19),lp+1)]
        r['iss_bills_D']=sb; r['iss_coupons_D']=sc; r['iss_bills_since']=sum(a for a,b in f); r['iss_coupons_since']=sum(b for a,b in f); r['iss_net5']=sum(a+b for a,b in past[-5:]); r['iss_net10']=sum(a+b for a,b in past[-10:]); r['iss_net20']=sum(a+b for a,b in past); r['iss_coupons_L']=split(DAYS[lp],T)[1]+split(DAYS[lp-1],T)[1]; r['iss_peak']=max(a+b for a,b in f); r['iss_after_drain']=min(a+b for a,b in f)
        r['fomc_between']=int(((FOMC>=T)&(FOMC<D)).any()); r['fomc_near']=int(((FOMC>=T-pd.Timedelta(days=3))&(FOMC<=D+pd.Timedelta(days=2))).any()); rows.append(r)
M=pd.DataFrame(rows).merge(X,left_on='T',right_index=True,how='left'); M['dy']=M.y-M.spr_last; M.to_csv('data/model_table.csv',index=False)
extra=[('D_*','calendar of the target day (month/quarter/year-end, turn, mid-month coupons, tax dates, GSE cash window, weekday, long weekend)','known in advance'),('L_*','calendar of the last published SOFR day','known in advance'),('net_settle_*, coupon_settle_D','TreasuryDirect announcements and maturity schedule','only announcements dated before T for both new issues and maturities; unannounced regular bills assumed equal to last week'),('ana_*','average excess spread on the same day-of-month position, last 3 occurrences (own calculation)','uses SOFR up to T-2'),('fomc_*','FOMC meeting calendar','scheduled in advance')]
pd.DataFrame(cat+extra,columns=['feature','source','availability']).to_csv('data/feature_catalogue.csv',index=False)
# ---- look-ahead pressure calendar for the next 12 business days (used by the app)
out=[]; i0=int(POS[M['T'].max()]); tri=sorted(AT)
for j in range(i0,i0+13):
    D=DAYS[j]; c=C.loc[D]; g=by.get(D); T=DAYS[i0]; k=None if g is None else g[g.announcementDate<T]; n,cp=net(D,T); a,b=analog(D,i0-2)
    need_coupon=(D in MID or c['me']==1) and cp==0; bills_known=bool(k is not None and len(k) and k.bill.any()); st='not announced yet' if need_coupon else 'none scheduled' if (k is None or not len(k)) and D.dayofweek not in (1,3) and abs(n)<.05 else ('announced' if (k is not None and len(k)) or D.dayofweek not in (1,3) else 'estimated from last week')
    tags=[t for t,on in [('Year-end',c['me']==1 and D.month==12),('Quarter-end',c['qe']==1 and D.month!=12),('Month-end',c['me']==1 and c['qe']==0),('First day of month',c['post1']==1),('Mid-month coupons',D in MID),('Tax date',D in AT),('GSE cash arrives',gse(j)['first']==1),('GSE cash week',gse(j)['in_']==1 and gse(j)['first']==0),('GSE cash leaves',gse(j)['out']==1),('Fed decision',D in set(FOMC)),('Before a long weekend',c['long_wkend']==1)] if on]
    out.append(dict(date=str(D.date()),net_settlement_bn=None if need_coupon else round(n,1),coupon_bn=round(cp,1),status=st,tags='|'.join(tags),usual_excess_bp=None if pd.isna(b) else round(b,1)))
pd.DataFrame(out).to_csv('data/outlook.csv',index=False)
# ---- issuance ladder, supply sensitivity and GSE cycle study for the app
T0=DAYS[i0]; sig=dict(asof=str(T0.date())); lad=[]
for j in range(i0-45,i0+13):
    D=DAYS[j]; T=T0 if j>=i0 else DAYS[j+1]; g=by.get(D); k=g[g.announcementDate<T] if g is not None else None; b,cn=split(D,T); c=C.loc[D]
    unk=j>=i0 and (D in MID or c['me']==1) and (k is None or not (~k.bill).any()); est=j>=i0 and D.dayofweek in(1,3) and not (k is not None and k.bill.any())
    lad.append(dict(d=str(D.date()),bills=round(b,1),coupons=None if unk else round(cn,1),gross_bills=round(float(k[k.bill].offer.sum()),1) if k is not None else 0,gross_coupons=round(float(k[~k.bill].offer.sum()),1) if k is not None else 0,status='unknown' if unk else 'estimated' if est else 'known',future=j>=i0,gse=gse(j)['in_']))
sig['ladder']=lad
wk={}
for j in range(i0-130,i0+1):
    b,cn=split(DAYS[j],DAYS[j+1]); q=wk.setdefault(str((DAYS[j]-pd.Timedelta(days=int(DAYS[j].dayofweek))).date()),[0,0]); q[0]+=b; q[1]+=cn
sig['weekly']=[dict(w=a,bills=round(x[0],1),coupons=round(x[1],1)) for a,x in sorted(wk.items())][1:]
Z=[]
for j in range(i0-260,i0-1):
    D=DAYS[j]; a=S.get(D); b=S.get(DAYS[j-1])
    if pd.isna(a) or pd.isna(b) or C.loc[D,'me']==1 or C.loc[D,'post1']==1 or iorb[D]!=iorb[DAYS[j-1]]: continue
    Z.append((sum(split(D,DAYS[j+1])),a-b))
Z=pd.DataFrame(Z,columns=['n','x']); sig['sensitivity']=[dict(label=l,n=int(k.sum()),bp=round(float(Z.x[k].mean()),2),up=round(float((Z.x[k]>0).mean()),2)) for l,k in [('Paydown over $20bn',Z.n<-20),('Paydown up to $20bn',(Z.n>=-20)&(Z.n<0)),('No settlement',Z.n==0),('New cash up to $20bn',(Z.n>0)&(Z.n<=20)),('New cash $20bn to $50bn',(Z.n>20)&(Z.n<=50)),('New cash over $50bn',Z.n>50)] if k.sum()>0]
volu=rate('sofr','volumeInBillions').reindex(DAYS).values; cyc=[]; path=[]
for q in sorted(GIN):
    i,o=GIN[q],GOUT[q]
    if i<6 or i>i0+25: continue
    r=dict(month=str(q),arrive=str(DAYS[i].date()),leave=str(DAYS[o].date()),days=o-i)
    if o<=i0-2 and not np.isnan(_sp[o]):
        pre=np.nanmean(_sp[i-5:i]); r.update(before=round(float(pre),1),inside=round(float(np.nanmean(_sp[i:o])),1),low=round(float(np.nanmin(_sp[i:o])),1),payout=round(float(_sp[o]),1),effect=round(float(np.nanmean(_sp[i:o])-pre),1),leave_move=round(float(_sp[o]-_sp[o-1]),1),vol=round(float((np.nanmean(volu[i:o])/np.nanmean(volu[i-5:i])-1)*100),1)); path.append([None if np.isnan(z) else round(float(z-pre),2) for z in list(_sp[i-5:i+4])+[_sp[o-1],_sp[o]]+list(_sp[o+1:o+4])])
    cyc.append(r)
f=lambda n:[round(float(np.nanmean([p[k] if p[k] is not None else np.nan for p in path[-n:]])),2) for k in range(14)]
nowc=next((q for q in sorted(GIN) if GOUT[q]>=i0),None); sig['gse']=dict(cycles=cyc[-16:],path12=f(12),path3=f(3),labels=['5 before','4 before','3 before','2 before','1 before','Cash arrives','Day 2','Day 3','Day 4','Last day','Cash leaves','1 after','2 after','3 after'],to_arrive=int(GIN[nowc]-i0),to_leave=int(GOUT[nowc]-i0),arrive=str(DAYS[GIN[nowc]].date()),leave=str(DAYS[GOUT[nowc]].date()),before_effect=round(float(gse_effect(i0-2)),1))
pd.DataFrame([(str(DAYS[j].date()),round(sum(split(DAYS[j],DAYS[j+1])),1)) for j in range(i0+1)],columns=['d','net']).to_csv('data/settled.csv',index=False)
with open('data/signals.json','w') as fo: json.dump(sig,fo,default=lambda o:o.item())
if __name__=='__main__':
    f=[c for c in M if c not in('T','D','last_value_date')]; print(M.shape,'features',len(cat)+len([c for c in M if c[:2] in('D_','L_') or c.startswith(('net','ana','coupon','fomc'))])); na=M[M['T']>='2023-09-01'][f].isna().mean(); print('missing share after Sep 2023:',na[na>0].round(3).to_dict())
    print(M[M['T']==M['T'].max()][['T','D','h','last_value_date','spr_last','net_settle_D','ana_D','srf_last','rrp_log','tga_bn','reserves_tn','gcf_minus_sofr']].to_string())
    W=pd.read_csv('data/wrightson_table_all_rows.csv',parse_dates=['report_date','target_date']); j=M.merge(W,left_on=['T','D'],right_on=['report_date','target_date']); print('own supply forecast vs Wrightson forecast: n',len(j),'corr',j.net_settle_D.corr(j.tsy_issuance.fillna(0)).round(3),'MAE',(j.net_settle_D-j.tsy_issuance.fillna(0)).abs().groupby(j.h).mean().round(1).to_dict())
