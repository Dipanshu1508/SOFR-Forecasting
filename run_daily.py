"""One command for the daily forecast. Run at about 07:00 New York time on a business day:
    python code/run_daily.py            (today)
Downloads fresh data, rebuilds features, checks freshness, refits, forecasts 1 and 5 business days ahead, and adds them to the prediction record data/ledger.jsonl."""
import subprocess,sys,os,json,pandas as pd
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0,'code'); from busdays import is_bd
T=pd.Timestamp(os.environ.get('ASOF') or pd.Timestamp.now(tz='America/New_York').date()); env={**os.environ,'ASOF':str(T.date()),'OMP_NUM_THREADS':'1'}
if not is_bd(T.date()): sys.exit(f'{T.date()} is not a SOFR business day; run on the next business day.')
def run(*a): print('>',' '.join(a),flush=True); subprocess.run([sys.executable,*a],check=True,env=env)
if '--no-download' not in sys.argv:
    run('code/10_download.py','raw'); L=json.load(open('raw/download_log.json')); bad=[x['name'] for x in L if x['status']!=200]
    if bad: sys.exit('STOP: these sources failed to download, so no forecast was made: '+', '.join(bad))
    run('code/11_settlements.py'); run('code/12_maturities.py')
prev=[d for d in pd.date_range(T-pd.Timedelta(days=15),T-pd.Timedelta(days=1)) if is_bd(d.date())]
def newest(f,k='effectiveDate'): return max(pd.Timestamp(x[k]) for x in json.load(open(f'raw/{f}.json'))['refRates'])
need=prev[-2]; warn=[]
if newest('sofr')<need: sys.exit(f'STOP: newest SOFR is {newest("sofr").date()}, but {need.date()} should be available.')
o=json.load(open('raw/ofr_repo.json'))['timeseries']['REPO-GCF_AR_T-P']['timeseries']['aggregation'][-1][0]
if pd.Timestamp(o)<need: warn.append(f'GC data is late (newest {o})')
t=max(x['record_date'] for x in json.load(open('raw/tga.json')))
if pd.Timestamp(t)<need: warn.append(f'Treasury cash data is late (newest {t})')
run('code/20_features.py'); run('code/56_learning.py'); run('code/50_forecast.py'); json.dump(warn,open('data/warnings.json','w')); run('code/55_ledger.py'); run('code/60_app_data.py'); print('Done. Warnings:',warn or 'none')
