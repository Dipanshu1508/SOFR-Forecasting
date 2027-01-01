"""Download every public source used. Usage: 10_download.py <raw_dir>. Records retrieval time; nothing is altered."""
import sys,json,time,requests,datetime as dt,os
o=sys.argv[1]; os.makedirs(o,exist_ok=True); S=requests.Session()
A,B='2023-05-01',str(dt.date.today()); log=[]
def stop(n,why): print(f'STOP: could not download {n} ({why}). Check the internet connection and try again.',flush=True); sys.exit(1)
def get(name,url,**p):
    for k in range(3):
        try:
            r=S.get(url,params=p,timeout=45)
            if r.status_code==200: break
        except Exception as e: r=None; err=str(e)[:150]
        time.sleep(2)
    ok=r is not None and r.status_code==200
    if ok: open(f'{o}/{name}','wb').write(r.content)
    log.append(dict(name=name,url=r.url if r is not None else url,status=r.status_code if r is not None else err,bytes=len(r.content) if ok else 0,retrieved=dt.datetime.now(dt.timezone.utc).isoformat()[:19])); print(log[-1]['name'],log[-1]['status'],log[-1]['bytes'],flush=True)
    if not ok: stop(name.rsplit('.',1)[0],f'status {r.status_code}' if r is not None else 'no connection')
    return r if ok else None
N='https://markets.newyorkfed.org/api/'
for t,g in [('sofr','secured'),('tgcr','secured'),('effr','unsecured')]: get(f'{t}.json',f'{N}rates/{g}/{t}/search.json',startDate=A,endDate=B)
get('repo_ops.json',N+'rp/results/search.json',startDate=A,endDate=B,operationTypes='Repo')
get('rrp_ops.json',N+'rp/reverserepo/propositions/search.json',startDate=A,endDate=B)

for s in 'IORB RRPONTSYAWARD WRBWFRBL WDTGAL WLRRAFOIAL WALCL DTB4WK DTB3 VIXCLS'.split(): get(f'fred_{s}.csv','https://fred.stlouisfed.org/graph/fredgraph.csv',id=s,cosd=A,coed=B)
F='https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/'
def pages(name,ep,flt,sort):
    d=[];p=1
    while True:
        r=S.get(F+ep,params={'filter':flt,'sort':sort,'page[size]':10000,'page[number]':p},timeout=120); j=r.json()
        if 'data' not in j: raise RuntimeError(r.text[:120])
        d+=j['data']
        if p>=j['meta']['total-pages']: break
        p+=1
    json.dump(d,open(f'{o}/{name}','w')); log.append(dict(name=name,url=F+ep,status=200,bytes=len(d),retrieved=dt.datetime.now(dt.timezone.utc).isoformat()[:19])); print(name,'rows',len(d),flush=True)
for a in [('tga.json','dts/operating_cash_balance',f'record_date:gte:{A}','record_date'),('debt_tx.json','dts/public_debt_transactions',f'record_date:gte:{A}','record_date'),('deposits.json','dts/deposits_withdrawals_operating_cash',f'record_date:gte:{A}','record_date')]:
    try: pages(*a)
    except Exception as e: stop(a[0].rsplit('.',1)[0],'Treasury Fiscal Data did not answer')
for y in range(2023,dt.date.today().year+1):
    for q in ('01-01','07-01'):
        if f'{y}-{q}'>str(dt.date.today()): continue
        e=f'{y}-06-30' if q=='01-01' else f'{y}-12-31'
        get(f'td_{y}_{q[:2]}.json','https://www.treasurydirect.gov/TA_WS/securities/search',format='json',dateFieldName='issueDate',startDate=f'{int(q[:2])}/1/{y}',endDate=f'{e[5:7]}/{e[8:]}/{y}')
get('td_announced.json','https://www.treasurydirect.gov/TA_WS/securities/announced',format='json',days=90)
O='https://data.financialresearch.gov/v1/'
get('ofr_repo.json',O+'series/dataset',dataset='repo',start_date=A)
get('pd_tsy_pos.json',N+'pd/get/PDPOSGST-TOT.json')
json.dump(log,open(f'{o}/download_log.json','w'),indent=1)
