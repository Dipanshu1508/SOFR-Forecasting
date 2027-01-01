"""All Treasury securities maturing May 2023 - Mar 2027, whenever issued (TreasuryDirect search by maturity date). Adds them to data/securities.csv."""
import requests,pandas as pd,json
x=[]
for m in pd.period_range('2023-05',pd.Timestamp.today()+pd.Timedelta(days=75),freq='M'):
    a,b=m.start_time,m.end_time
    r=requests.get('https://www.treasurydirect.gov/TA_WS/securities/search',params=dict(format='json',dateFieldName='maturityDate',startDate=f'{a.month}/{a.day}/{a.year}',endDate=f'{b.month}/{b.day}/{b.year}'),timeout=60); r.raise_for_status(); x+=r.json()
json.dump(x,open('raw/td_by_maturity.json','w')); d=pd.DataFrame(x)
for c in ['issueDate','announcementDate','maturityDate']: d[c]=pd.to_datetime(d[c].str[:10],errors='coerce')
d['offer']=pd.to_numeric(d.offeringAmount,errors='coerce')/1e9
s=pd.read_csv('data/securities.csv',parse_dates=['issueDate','announcementDate','maturityDate']); n=len(s)
s=pd.concat([s,d[s.columns.intersection(d.columns)]]).drop_duplicates(['cusip','issueDate']).sort_values('issueDate'); s.to_csv('data/securities.csv',index=False)
print('rows',n,'->',len(s),'offer missing',s.offer.isna().sum(),'announce missing',s.announcementDate.isna().sum(), s[s.offer.isna()].issueDate.describe()[['min','max']].tolist() if s.offer.isna().any() else '')
