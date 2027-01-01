"""After the SOFR is published: compares prediction with outcome and names the most likely cause of a miss, using only measured facts."""
import json,pandas as pd,numpy as np
class Ctx:
    def __init__(s):
        rt=lambda n,f='percentRate':pd.Series({x['effectiveDate']:x.get(f) for x in json.load(open(f'raw/{n}.json'))['refRates']}).astype(float).sort_index()
        s.sofr=rt('sofr'); s.vol=rt('sofr','volumeInBillions'); s.p99=(rt('sofr','percentPercentile99')-s.sofr)*100; i=pd.read_csv('raw/fred_IORB.csv').set_index('observation_date').IORB; s.i=i; s.y=((s.sofr-i.reindex(s.sofr.index).ffill())*100).round(1)
        O=json.load(open('raw/ofr_repo.json'))['timeseries']['REPO-GCF_AR_T-P']['timeseries']['aggregation']; g=pd.Series({a:b for a,b in O if b is not None}).astype(float); s.gc=(g-i.reindex(g.index).ffill())*100
        q={}
        for o in json.load(open('raw/repo_ops.json'))['repo']['operations']:
            if o['term']=='Overnight': q[o['operationDate']]=q.get(o['operationDate'],0)+float(o.get('totalAmtAccepted') or 0)/1e9
        s.srf=q; s.set=pd.read_csv('data/settled.csv').set_index('d').net; s.ix=list(s.sofr.index); s.pos={d:k for k,d in enumerate(s.ix)}
    def review(s,r):
        d=r['d']
        if d not in s.pos: return None
        last_d=r.get('last_date') or s.ix[s.pos[r['made_for']]-2] if r['made_for'] in s.pos else r.get('last_date')
        y=s.y[d]; p=(r['f']-r['iorb'])*100; fed=(s.i[d]-r['iorb'])*100; prev=s.ix[s.pos[last_d]+1] if last_d in s.pos and s.pos[last_d]+1<len(s.ix) else None
        early=s.y[prev]-r['last'] if prev and prev<r['made_for'] else 0.0; late=y-r['last']-early; exp=p-r['last']; miss=p-y            # miss: predicted minus actual, rate change excluded
        gc=(s.gc.get(d,np.nan)-s.gc.get(last_d,np.nan)); srf=s.srf.get(d,0.0); k=s.pos[d]; v=(s.vol[d]/s.vol.iloc[max(0,k-20):k].mean()-1)*100; act=float(s.set.get(d,np.nan)); ex=r.get('supply'); sup=act-ex if ex is not None and act==act else None
        a=abs(miss); up=miss<0; c='No clear cause in the data'; 
        if abs(fed)>=5: c='The Fed changed rates'
        elif a<2: c='On target (within 2 bp)'
        elif abs(early)>=2 and (early>0)==up and abs(early)>=a*.5: c='SOFR had already moved before 7:00'
        elif up and srf>=5: c='Funding stress, Fed backstop used'
        elif sup is not None and abs(sup)>=10 and (sup>0)==up: c='Treasury supply differed from the estimate'
        elif up and act==act and act>20: c='Rose more than expected on a heavy supply day'
        elif not up and act==act and act>20: c='Rose less than expected on a heavy supply day'
        elif r.get('me'): c='Fell on month-end, no other cause found'
        elif r.get('gse'): c='Fell in GSE week, no other cause found'
        elif gc==gc and abs(gc-exp)>=2 and (gc>exp)==up: c='GC repo moved more than expected'
        elif y<r['last']-1.5 and not up: c='Gap eased faster than expected'
        f=lambda z,n=1:None if z is None or z!=z else round(float(z),n)
        return dict(cause=c,expected=f(exp),early=f(early),late=f(late),fed=f(fed),miss=f(miss),gc=f(gc),srf=f(srf),vol=f(v),tail=f(s.p99[d]),supply_expected=f(ex),supply_actual=f(act))
