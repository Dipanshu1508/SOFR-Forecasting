"""The program's own prediction record. Append-only: a saved prediction is never edited or deleted, and each line carries a fingerprint of the one before it, so changes are detectable.
The first prediction for a day and horizon is the official one. Later runs for the same day are kept as reruns and not scored. python code/55_ledger.py [verify]"""
import json,hashlib,os,sys,datetime as dt
F='data/ledger.jsonl'; H=lambda r:hashlib.sha256(json.dumps({k:v for k,v in r.items() if k!='hash'},sort_keys=True).encode()).hexdigest()[:16]
def read():
    return [json.loads(l) for l in open(F,encoding='utf-8') if l.strip()] if os.path.exists(F) else []
def check(R):
    p='start'
    for i,r in enumerate(R):
        if r['prev']!=p or r['hash']!=H(r): return i+1
        p=r['hash']
    return 0
def add(rows):
    R=read(); bad=check(R)
    if bad: print(f'WARNING: line {bad} of the prediction record was changed after it was saved.')
    prev=R[-1]['hash'] if R else 'start'; have={(r['made_for'],r['h']) for r in R}
    with open(F,'a',encoding='utf-8') as f:
        for r in rows: r=dict(r,official=(r['made_for'],r['h']) not in have,prev=prev); r['hash']=prev=H(r); f.write(json.dumps(r)+'\n')
if __name__=='__main__':
    if 'verify' in sys.argv: b=check(read()); print('Record intact' if not b else f'Changed at line {b}'); sys.exit(bool(b))
    now=dt.datetime.now(dt.timezone.utc).isoformat()[:19]+'Z'
    if not os.path.exists(F) and os.path.exists('data/forecast_log.csv'):      # bring in predictions made by version 1
        import pandas as pd
        L=pd.read_csv('data/forecast_log.csv'); add([dict(made_at=None,made_for=str(r.forecast_made_7am_ET),h=int(r.days_ahead),d=str(r.SOFR_value_date),f=r.SOFR_forecast_pct,lo=r.low_10pct,hi=r.high_90pct,p=r.prob_rise_over_5bp,iorb=r.assumed_IORB_pct,last=r.last_published_spread_bp,model='1.0',drivers={x.rsplit(' ',1)[0]:float(x.rsplit(' ',1)[1]) for x in str(r.main_drivers_bp_vs_average_day).split('; ')}) for r in L.itertuples()])
    J=json.load(open('data/latest.json')); add([dict(made_at=now,made_for=r['made_for'],h=r['h'],d=r['d'],f=r['f'],lo=r['lo'],hi=r['hi'],p=r['p'],iorb=r['iorb'],last=r['last'],model=J['model'],base=r['base'],alt=r['alt'],learning=r['learning'],last_date=r['last_date'],drivers=r['drivers']) for r in J['forecasts']]); print('prediction record:',len(read()),'lines')
