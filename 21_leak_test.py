"""Look-ahead test. For a cutoff day T0, delete every observation not public at 07:00 on T0, rebuild features, compare the T0 rows with the full build."""
import re,subprocess,sys,os,shutil,pandas as pd,numpy as np,json,tempfile
sys.path.insert(0,'code'); from busdays import is_bd
full=pd.read_csv('data/model_table.csv',parse_dates=['T','D']); src=open('code/20_features.py').read(); days=[d for d in pd.date_range('2023-05-01','2027-01-15') if is_bd(d.date())]
lag={'sofr':2,'tgcr':2,'bgcr':2,'effr':2,'obfr':2}; H4={'WRBWFRBL','WDTGAL','WLRRAFOIAL','WALCL','WRESBAL'}
bad=0
for t0 in ['2024-03-28','2024-09-19','2024-12-31','2025-04-15','2025-09-30','2025-12-01','2026-03-16','2026-06-15']:
    T0=pd.Timestamp(t0); p=days.index(T0); lim=lambda k:days[p-k]
    td=tempfile.mkdtemp(); shutil.copytree('code',td+'/code'); shutil.copytree('raw',td+'/raw'); shutil.copytree('data',td+'/data'); r=td+'/raw/'
    for n in lag: j=json.load(open(r+n+'.json')); j['refRates']=[x for x in j['refRates'] if pd.Timestamp(x['effectiveDate'])<=lim(2)]; json.dump(j,open(r+n+'.json','w'))
    o=json.load(open(r+'ofr_repo.json'))
    for k,v in o['timeseries'].items(): L=lim(3) if 'TRI' in k else lim(2); v['timeseries']['aggregation']=[x for x in v['timeseries']['aggregation'] if pd.Timestamp(x[0])<=L]
    json.dump(o,open(r+'ofr_repo.json','w'))
    for f in os.listdir(r):
        if f.startswith('fred_'):
            k=f[5:-4]; x=pd.read_csv(r+f); d=pd.to_datetime(x.observation_date); L=T0 if k=='IORB' else lim(1) if k=='RRPONTSYAWARD' else lim(3) if k in H4 else lim(2); x[d<=L].to_csv(r+f,index=False)
    for f in ('repo_ops.json','rrp_ops.json'): j=json.load(open(r+f)); j['repo']['operations']=[x for x in j['repo']['operations'] if pd.Timestamp(x['operationDate'])<T0]; json.dump(j,open(r+f,'w'))
    j=json.load(open(r+'tga.json')); json.dump([x for x in j if pd.Timestamp(x['record_date'])<=lim(2)],open(r+'tga.json','w'))
    j=json.load(open(r+'pd_tsy_pos.json')); j['pd']['timeseries']=[x for x in j['pd']['timeseries'] if pd.Timestamp(x['asofdate'])<=lim(8)]; json.dump(j,open(r+'pd_tsy_pos.json','w'))
    s=pd.read_csv(td+'/data/securities.csv',parse_dates=['announcementDate']); s[s.announcementDate<T0].to_csv(td+'/data/securities.csv',index=False)
    e=subprocess.run([sys.executable,'code/20_features.py'],cwd=td,capture_output=True,text=True); 
    if not os.path.exists(td+'/data/model_table.csv') or e.returncode and 'KeyError' in e.stderr and False: print(e.stderr[-500:])
    m=pd.read_csv(td+'/data/model_table.csv',parse_dates=['T','D']); a=full[full['T']==T0].set_index('h'); b=m[m['T']==T0].set_index('h')
    skip={'T','D','sofr','y','dy','iorb_actual','last_value_date'}; ch=[(h,c,a.at[h,c],b.at[h,c]) for h in (1,5) for c in a if c not in skip and not (pd.isna(a.at[h,c]) and pd.isna(b.at[h,c])) and not np.isclose(float(a.at[h,c]),float(b.at[h,c]),atol=1e-6)]
    print(t0,'rebuild ok' if e.returncode==0 else 'rebuild error '+e.stderr[-200:],'changed features:',ch); bad+=len(ch); shutil.rmtree(td)
print('TOTAL CHANGED',bad)
