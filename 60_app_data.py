"""Collects everything the app shows into data/app.json."""
import json,glob,os,datetime as dt,importlib.util,pandas as pd,numpy as np
s=importlib.util.spec_from_file_location('l','code/55_ledger.py'); led=importlib.util.module_from_spec(s); s.loader.exec_module(led)
rows=lambda d:json.loads(d.to_json(orient='records'))
J=json.load(open('data/latest.json')); G=json.load(open('data/signals.json'))
rt=lambda n,f='percentRate':pd.Series({x['effectiveDate']:x.get(f) for x in json.load(open(f'raw/{n}.json'))['refRates']}).astype(float).sort_index()
def fred(k): x=pd.read_csv(f'raw/fred_{k}.csv').set_index('observation_date')[k]; return pd.to_numeric(x,errors='coerce').dropna()
sofr,vol=rt('sofr'),rt('sofr','volumeInBillions'); iorb=fred('IORB'); full=pd.Index(sorted(set(iorb.index)|set(sofr.index))); I=iorb.reindex(full).ffill(); at=lambda s:I.reindex(s.index).ffill()
spr=((sofr-at(sofr))*100).round(1); top=rt('effr','targetRateTo'); rrpr=fred('RRPONTSYAWARD')
O=json.load(open('raw/ofr_repo.json'))['timeseries']; ofr=lambda k:pd.Series({a:b for a,b in O[k]['timeseries']['aggregation'] if b is not None}).astype(float)
srf={}; 
for o in json.load(open('raw/repo_ops.json'))['repo']['operations']:
    if o['term']=='Overnight': srf[o['operationDate']]=srf.get(o['operationDate'],0)+float(o.get('totalAmtAccepted') or 0)/1e9
rrp={o['operationDate']:float(o.get('totalAmtAccepted') or 0)/1e9 for o in json.load(open('raw/rrp_ops.json'))['repo']['operations']}
t=pd.DataFrame(json.load(open('raw/tga.json'))); t=t[t.account_type.str.contains('Closing')]; tga=pd.Series(pd.to_numeric(t.open_today_bal).values/1e3,index=t.record_date).sort_index()
pdp=pd.Series({x['asofdate']:float(x['value'])/1e3 for x in json.load(open('raw/pd_tsy_pos.json'))['pd']['timeseries'] if x['value'] not in('*','')}).sort_index()
def ser(s,name,unit,note,n=90,k=5,kl='5 days'): s=s.dropna().iloc[-n:]; return dict(name=name,unit=unit,note=note,dates=list(s.index),values=[round(float(v),3) for v in s],last=round(float(s.iloc[-1]),3),chg=round(float(s.iloc[-1]-s.iloc[-1-k]),3),chg_label=kl)
gc=ofr('REPO-GCF_AR_T-P'); b=lambda s:((s-at(s))*100)
MK=[ser(spr,'SOFR to IORB','bp','Above zero, cash is dearer than parking it at the Fed'),ser(b(gc),'GC repo to IORB','bp','General collateral, the core funding trade'),ser(b(rt('tgcr')),'Tri-party (TGCR) to IORB','bp','Where money funds lend'),ser(b(rt('effr')),'Fed funds to IORB','bp','Moves late, when reserves are scarce'),ser((rt('sofr','percentPercentile99')-sofr)*100,'SOFR 99th percentile gap','bp','What the most stretched borrowers pay above the median'),ser(vol,'SOFR volume','$bn','Transactions behind the rate'),ser(pd.Series(srf).sort_index(),'Standing repo take-up','$bn','Use of the Fed backstop, a stress sign'),ser(pd.Series(rrp).sort_index(),'ON RRP take-up','$bn','Spare cash left at the Fed'),ser(fred('WRBWFRBL')/1e6,'Bank reserves','$tn','Weekly, Wednesday',52,4,'4 weeks'),ser(tga,'Treasury cash balance','$bn','A rising balance drains reserves'),ser(pdp,'Dealer Treasury holdings','$bn','Weekly net position that dealers must fund',52,4,'4 weeks'),ser(b(fred('DTB4WK')),'4-week bill to IORB','bp','Bills compete with repo for cash')]
h=sofr.index[-130:]; hist=[dict(d=d,s=float(sofr[d]),i=float(I[d]),t=float(top.reindex(top.index.union([d])).ffill()[d]),r=float(rrpr.reindex(rrpr.index.union([d])).ffill()[d])) for d in h]
# --- predictions: the live record plus the walk-forward replay
act=lambda d:None if d not in sofr.index else float(sofr[d])
idx=list(sofr.index); L=[]
for r in led.read():
    a=act(r['d']); late=False
    if r['made_at'] and a is not None:
        nx=[x for x in pd.bdate_range(r['d'],periods=6)[1:]][0]; late=r['made_at']>f'{nx:%Y-%m-%d}T13:00:00Z'       # target already published
    L.append({**{k:r[k] for k in('made_at','made_for','h','d','f','lo','hi','p','iorb','last','model','official','drivers')},'last_date':r.get('last_date'),'alt':r.get('alt'),'base':r.get('base'),'actual':a,'late':late,'kind':'live'})
R=pd.read_csv('data/replay.csv'); off={(r['made_for'],r['h']) for r in L if r['official']}; rep=rows(R); 
for r in rep: r['drivers']=json.loads(r['drivers']); r['kind']='replay'; r['actual']=act(r['d'])
s2=importlib.util.spec_from_file_location('rv','code/58_review.py'); rv=importlib.util.module_from_spec(s2); s2.loader.exec_module(rv); CX=rv.Ctx(); RK={(r['made_for'],r['h']):r for r in rep}
for r in L:                       # calendar facts for live rows come from the replay of the same morning
    q=RK.get((r['made_for'],r['h'])); 
    if q: r.update({k:q[k] for k in('gse','me','mid','tax','supply','last_date')})
for r in L+rep: r['review']=CX.review(r) if r['actual'] is not None else None
P=[r for r in rep if (r['made_for'],r['h']) not in off]
LE=json.load(open('data/learning.json')) if os.path.exists('data/learning.json') else None; LT=pd.read_csv('data/learning_test.csv'); PAT={};CAU={}
for hh in(1,5):
    z=[r for r in sorted(rep,key=lambda r:r['d']) if r['h']==hh and r['review']]; w=pd.DataFrame([{**r['review'],**{k:r[k] for k in('d','gse','me','mid','tax','supply')}} for r in z]); one=w.tail(252); w6=w.tail(60)
    CAU[hh]=[dict(cause=c,n=int(len(g)),avg=round(float(g.miss.abs().mean()),1),low=int((g.miss<0).sum())) for c,g in sorted(w6.groupby('cause'),key=lambda q:-len(q[1]))]
    PAT[hh]=[]
    for n,k in [('Last 20 forecasts',w.index>=len(w)-20),('Last 60 forecasts',w.index>=len(w)-60),('Last year',w.index>=len(w)-252),('GSE cash week, last year',(w.gse==1)&(w.index>=len(w)-252)),('Heavy supply, last year',(w.supply>20)&(w.index>=len(w)-252)),('Month-end, last year',(w.me==1)&(w.index>=len(w)-252)),('Tax dates, last year',(w.tax==1)&(w.index>=len(w)-252))]:
        g=w.miss[k]; PAT[hh].append(dict(name=n,n=int(len(g)),bias=round(float(g.mean()),1),clear=bool(len(g)>=10 and abs(g.mean())>2*g.std()/len(g)**.5)))
SH={hh:dict(now=round(float((f['alt']-f['base'])*100),2)) for hh,f in((q['h'],q) for q in J['forecasts'])}
D=R[R.actual.notna()].copy(); D['iact']=[float(I.get(d,np.nan)) for d in D.d]; D['chg']=D.iact!=D.iorb; D['miss']=((D.f-D.iorb)*100-((D.actual-D.iact)*100)); D['last_miss']=D['last']-((D.actual-D.iact)*100).round(1); D['rise']=((D.actual-D.iact)*100-D['last']).round(1); D['inr']=((D.f-D.iorb)*100-D.miss>=(D.lo-D.iorb)*100-1e-6)&((D.f-D.iorb)*100-D.miss<=(D.hi-D.iorb)*100+1e-6)
def sit(z):
    return dict(n=len(z),model=round(z.miss.abs().mean(),2),last=round(z.last_miss.abs().mean(),2),inside=round(float(z.inr.mean()),3),bias=round(z.miss.mean(),2)) if len(z) else None
SIT={}; CAL={}; ROLL={}
for hh in(1,5):
    z=D[D.h==hh].sort_values('d'); one=z.tail(252)
    SIT[hh]=[dict(name=n,**sit(one[k(one)])) for n,k in [('All days',lambda q:q.h>0),('GSE cash week',lambda q:q.gse==1),('Heavy supply (over $20bn)',lambda q:q.supply>20),('Paydown (over $20bn)',lambda q:q.supply<-20),('Month-end',lambda q:q.me==1),('Mid-month coupon date',lambda q:q.mid==1),('Tax date',lambda q:q.tax==1),('Spike (rise above 5 bp)',lambda q:q.rise>5)] if k(one).sum()]
    CAL[hh]=[dict(lo=a,hi=c,n=int(k.sum()),said=round(float(z.p[k].mean()),3),happened=round(float((z.rise[k]>5).mean()),3)) for a,c in [(0,.05),(.05,.15),(.15,.3),(.3,.5),(.5,1.01)] for k in [(z.p>=a)&(z.p<c)] if k.sum()]
    q=z.assign(m=z.miss.abs().rolling(20).mean(),l=z.last_miss.abs().rolling(20).mean()).tail(252); ROLL[hh]=[dict(d=a,m=round(b_,2),l=round(c_,2)) for a,b_,c_ in zip(q.d,q.m,q.l)]
# --- auctions
x=[r for f in sorted(glob.glob('raw/td_20*.json')) for r in json.load(open(f))]+json.load(open('raw/td_announced.json')); A=pd.DataFrame(x).rename(columns={'competitiveAuctionCloseDate':'auctionDate','totalParAwardedInsideOfOfferingAmount':'awarded','primaryDealersCompetitiveParAwarded':'dealer'})
for c in('offeringAmount','bidToCoverRatio','highYield','highRate','awarded','dealer'):
    A[c]=pd.to_numeric(A[c],errors='coerce') if c in A else np.nan
for c in('auctionDate','issueDate','announcementDate','maturityDate'): A[c]=A[c].str[:10]
A['done']=A.bidToCoverRatio.notna(); A=A.sort_values('done',ascending=False).drop_duplicates(['cusip','issueDate']).sort_values(['auctionDate','issueDate']); A['ty']=A['type'].fillna(A.securityType); A['yr']=A.originalSecurityTerm.fillna('').where(A.reopening.eq('Yes')&A.ty.ne('Bill')&A.originalSecurityTerm.fillna('').ne(''),A.securityTerm); A['term']=A.yr+' '+A.ty.replace({'Bill':'bill','Note':'note','Bond':'bond','CMB':'cash bill'}); A['key']=A.term; A['prev']=A.groupby('key').offeringAmount.shift(1)
t0=J['made_for']; U=A[(~A.done)&(A.issueDate>=t0)&(A.announcementDate<=t0)]; V=A[A.done].tail(16).iloc[::-1]; av=A[A.done].groupby('key').bidToCoverRatio.apply(lambda s:s.iloc[-9:-1].mean())
n0=lambda v:None if pd.isna(v) else float(v)
AU=dict(upcoming=[dict(term=r.term,auction=r.auctionDate,settle=r.issueDate,size=r.offeringAmount/1e9,change=n0((r.offeringAmount-r.prev)/1e9),announced=r.announcementDate) for r in U.itertuples()],results=[dict(term=r.term,auction=r.auctionDate,settle=r.issueDate,size=r.offeringAmount/1e9,cover=n0(r.bidToCoverRatio),avg_cover=n0(av.get(r.key,np.nan)),dealers=n0(r.dealer/r.awarded) if r.awarded else None,rate=n0(r.highRate if pd.notna(r.highRate) else r.highYield)) for r in V.itertuples()])
# --- data freshness
nw=lambda s:max(s.index)
S=[('SOFR, percentiles and volume','New York Fed','Daily',nw(sofr)),('Tri-party rate (TGCR)','New York Fed','Daily',nw(rt('tgcr'))),('Standing repo','New York Fed','Daily',max(srf)),('ON RRP','New York Fed','Daily',max(rrp)),('GC repo (GCF Treasury)','OFR','Daily',nw(gc)),('Cleared bilateral repo','OFR','Daily',nw(ofr('REPO-DVP_AR_OO-P'))),('Tri-party repo','OFR','Daily',nw(ofr('REPO-TRI_AR_T-P'))),('IORB','Federal Reserve','On change',nw(iorb)),('Bank reserves','Federal Reserve H.4.1','Weekly',nw(fred('WRBWFRBL'))),('Treasury cash balance','Treasury','Daily',nw(tga)),('Auction announcements','TreasuryDirect','Most days',A.announcementDate.max()),('Treasury bills','Federal Reserve H.15','Daily',nw(fred('DTB4WK'))),('Dealer positions','New York Fed','Weekly',nw(pdp)),('VIX','CBOE via FRED','Daily',nw(fred('VIXCLS')))]
RT=pd.read_csv('data/results_table.csv').round(2); PT=pd.read_csv('data/priority_test.csv')
log=json.load(open('raw/download_log.json')); 
# --- plain-English briefing
from_=lambda d:pd.Timestamp(d).strftime('%a %-d %b') if os.name!='nt' else pd.Timestamp(d).strftime('%a %#d %b')
f1,f5=J['forecasts'][0],J['forecasts'][1]; sp=lambda r:(r['f']-r['iorb'])*100; bn=lambda v:f"${abs(v):,.0f}bn"; g=G['gse']; W=json.loads(pd.read_csv('data/outlook.csv').to_json(orient='records'))
fut=[x for x in G['ladder'] if x['future'] and x['d']<=f5['d'] and x['d']>t0]; tot=sum(x['bills']+(x['coupons'] or 0) for x in fut); nc=next((x for x in G['ladder'] if x['future'] and x['status']=='unknown'),None)
B=[dict(k='Direction',t=f"The model sees SOFR {abs(sp(f1)):.1f} bp {'above' if sp(f1)>=0 else 'below'} IORB on {from_(f1['d'])}, then {abs(sp(f5)):.1f} bp {'above' if sp(f5)>=0 else 'below'} by {from_(f5['d'])}. The last published gap was {f1['last']:+.0f} bp."),
 dict(k='Issuance',t=(f"Treasury settlements {'take in' if tot>0 else 'return'} about {bn(tot)} of cash, net, between now and {from_(f5['d'])}." if abs(tot)>=1 else f"Treasury settlements are close to neutral through {from_(f5['d'])}.")+(f" The next coupon settlement, {from_(nc['d'])}, is not sized yet." if nc else '')),
 dict(k='GSE cash',t=(f"Fannie Mae and Freddie Mac cash is in the market until {from_(g['leave'])}." if g['to_arrive']<=0 else f"GSE cash arrives {from_(g['arrive'])}, in {g['to_arrive']} business days, and leaves {from_(g['leave'])}.")+f" In the last three cycles SOFR averaged {abs(g['before_effect']):.1f} bp {'lower' if g['before_effect']<0 else 'higher'} while it was there than in the five days before."),
 dict(k='Risk',t=f"Odds of a jump above 5 bp: {f1['p']*100:.0f}% for {from_(f1['d'])}, {f5['p']*100:.0f}% for {from_(f5['d'])}."+(f" The standing repo facility lent {bn(srf[max(srf)])} on {from_(max(srf))}, a sign of tight cash." if srf[max(srf)]>=5 else ''))]
warn=json.load(open('data/warnings.json')) if os.path.exists('data/warnings.json') else []
clean=lambda o:{k:clean(v) for k,v in o.items()} if isinstance(o,dict) else [clean(v) for v in o] if isinstance(o,(list,tuple)) else None if isinstance(o,float) and not np.isfinite(o) else o
json.dump(clean(dict(built=dt.datetime.now(dt.timezone.utc).isoformat()[:19]+'Z',made_for=t0,model=J['model'],warnings=warn,briefing=B,forecasts=J['forecasts'],whatif=J['supply_whatif'],history=hist,calendar=W,signals=G,auctions=AU,market=MK,live=L,replay=P,record_ok=led.check(led.read())==0,learning=dict(state=LE,test=rows(LT[LT.rule.isin(['none','mean40 x0.3','decay3 x0.3','decay3 x0.8','mean5 x0.5','same kind of day x0.5'])]),patterns=PAT,causes=CAU,correction=SH),situations=SIT,calibration=CAL,rolling=ROLL,sealed=rows(RT[RT.period.str.contains('HOLD-OUT')&(RT.group=='all days')]),priority=rows(PT),sources=[dict(name=a,by=b_,freq=c,newest=str(d)[:10]) for a,b_,c,d in S])),open('data/app.tmp','w')); os.replace('data/app.tmp','data/app.json'); print('app data ready',os.path.getsize('data/app.json'))
