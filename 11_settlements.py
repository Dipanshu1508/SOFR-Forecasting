"""Treasury settlements known by 7:00 ET on day T.  Usage: 11_settlements.py  (writes data/securities.csv, data/dts_flows.csv)"""
import json,glob,pandas as pd,numpy as np
x=[r for f in sorted(glob.glob('raw/td_20*.json'))+['raw/td_announced.json'] for r in json.load(open(f))]
d=pd.DataFrame(x).drop_duplicates(['cusip','issueDate'])
for c in ['issueDate','announcementDate','maturityDate']: d[c]=pd.to_datetime(d[c].str[:10],errors='coerce')
d['pub_mat']=pd.to_numeric(d['estimatedAmountOfPubliclyHeldMaturingSecuritiesByType'],errors='coerce')/1e9 if 'estimatedAmountOfPubliclyHeldMaturingSecuritiesByType' in d else np.nan
d['offer']=pd.to_numeric(d.offeringAmount,errors='coerce')/1e9
d[['cusip','securityType','securityTerm','announcementDate','issueDate','maturityDate','offer','pub_mat']].sort_values('issueDate').to_csv('data/securities.csv',index=False)
t=pd.DataFrame(json.load(open('raw/debt_tx.json'))); t['date']=pd.to_datetime(t.record_date); t['a']=pd.to_numeric(t.transaction_today_amt,errors='coerce')/1e3
m=t[(t.security_market=='Marketable')&~t.security_type.str.contains('Increment|Financing',na=False)]
o=pd.DataFrame({'issues':m[m.transaction_type=='Issues'].groupby('date').a.sum(),'redemptions':m[m.transaction_type=='Redemptions'].groupby('date').a.sum()})
w=pd.DataFrame(json.load(open('raw/deposits.json'))); w['date']=pd.to_datetime(w.record_date); w['a']=pd.to_numeric(w.transaction_today_amt,errors='coerce')/1e3
o['interest']=w[w.transaction_catg=='Interest on Treasury Securities'].groupby('date').a.sum()
o['tax_receipts']=w[(w.transaction_type=='Deposits')&w.transaction_catg.str.startswith('Taxes',na=False)].groupby('date').a.sum()
o.to_csv('data/dts_flows.csv')
if __name__=='__main__':
    print(sorted(k for k in x[-1] if 'ate' in k)[:40]); print(d.offer.notna().mean(),d.pub_mat.notna().mean(),d.announcementDate.notna().mean())
    d['lead']=(d.issueDate-d.announcementDate).dt.days; print(d.groupby('securityType').lead.describe()[['count','min','50%','max']]); print(t.security_type.value_counts().index.tolist()); print(o.describe().round(1))
    D=pd.read_csv('data/wrightson_table_all_rows.csv',parse_dates=['target_date']); b=D[D.target_is_sofr_day.astype(bool)].copy(); b['w']=b.tsy_issuance.fillna(0)
    off=d.groupby('issueDate').offer.sum()
    for n,s in {'issues-redemptions':o.issues-o.redemptions,'less interest':o.issues-o.redemptions-o.interest.fillna(0)}.items():
        b['s']=b.target_date.map(s)
        for r in (False,True):
            q=b[(b.sofr_red==r)&b.s.notna()]; print(n,'forecast rows' if r else 'actual rows',len(q),'corr',round(q.s.corr(q.w),3),'MAE bn',round((q.s-q.w).abs().mean(),1),'bias',round((q.s-q.w).mean(),1))
    q=b[b.sofr_red==False].copy(); q['s']=q.target_date.map(o.issues-o.redemptions-o.interest.fillna(0)); q['off']=q.target_date.map(off); q['red']=q.target_date.map(o.redemptions);q['iss']=q.target_date.map(o.issues); q['e']=q.s-q.w; print(q.sort_values('e')[['target_date','w','s','off','iss','red','e']].iloc[[0,1,2,3,-4,-3,-2,-1]].to_string())
