"""Decides whether the self-correction is switched on. It runs in the shadows from day one: every live forecast saves both the plain model and the corrected number.
Switch on, per horizon: at least 40 scored live forecasts, corrected version better by 0.05 bp or more on the last 60, and the gain is unlikely to be chance (t above 1.5). Switch off by the same rule in reverse."""
import json,os,importlib.util,datetime as dt,numpy as np
s=importlib.util.spec_from_file_location('l','code/55_ledger.py'); led=importlib.util.module_from_spec(s); s.loader.exec_module(led)
F='data/learning.json'; NEED=40
def main():
    L=json.load(open(F)) if os.path.exists(F) else dict(active={'1':False,'5':False},log=[])
    sofr={x['effectiveDate']:x['percentRate'] for x in json.load(open('raw/sofr.json'))['refRates']}; L['score']={}
    for h in ('1','5'):
        R=sorted([r for r in led.read() if r['official'] and str(r['h'])==h and r.get('alt') is not None and r['d'] in sofr and r['made_at'] and r['made_at'][:10]<=r['d']],key=lambda r:r['d'])[-60:]
        g=np.array([abs(r['base']-sofr[r['d']])-abs(r['alt']-sofr[r['d']]) for r in R])*100; n=len(g); gain=float(g.mean()) if n else None; t=float(g.mean()/(g.std(ddof=1)/n**.5)) if n>2 and g.std()>0 else 0.0
        L['score'][h]=dict(n=n,need=NEED,gain=gain,base=float(np.mean([abs(r['base']-sofr[r['d']])*100 for r in R])) if n else None,alt=float(np.mean([abs(r['alt']-sofr[r['d']])*100 for r in R])) if n else None)
        new=L['active'][h]
        if n>=NEED and gain>=.05 and t>1.5: new=True
        if n>=NEED and gain<=-.05 and t<-1.5: new=False
        if new!=L['active'][h]: L['active'][h]=new; L['log'].append(dict(date=str(dt.date.today()),h=int(h),on=new,gain=round(gain,2),n=n))
    json.dump(L,open(F,'w'),indent=1); print('self-correction active:',L['active'],'| scored live:',{h:x['n'] for h,x in L['score'].items()})
if __name__=='__main__': main()
