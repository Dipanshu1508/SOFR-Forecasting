"""Clean SOFR.xlsx: keep dated rows, sort oldest first, check calendar and value logic. Usage: 03_load_sofr.py <xlsx> <data_dir>"""
import sys,os,hashlib,warnings,pandas as pd; warnings.filterwarnings('ignore')
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from busdays import is_bd
x=pd.read_excel(sys.argv[1]); x=x[x['Effective Date'].notna()&(x['Effective Date'].astype(str).str.strip()!='')]
x['date']=pd.to_datetime(x['Effective Date'],format='%m/%d/%Y')
d=x.rename(columns={'Rate (%)':'sofr','1st Percentile (%)':'p1','25th Percentile (%)':'p25','75th Percentile (%)':'p75','99th Percentile (%)':'p99','Volume ($Billions)':'volume_bn'})[['date','sofr','p1','p25','p75','p99','volume_bn']].sort_values('date').reset_index(drop=True)
print('rate types',x['Rate Type'].unique(),'rows',len(d),d.date.min().date(),d.date.max().date(),'dups',d.date.duplicated().sum(),'blanks',d.isna().sum().sum())
exp=[t for t in pd.date_range(d.date.min(),d.date.max()) if is_bd(t.date())]
print('expected-but-absent',sorted(set(exp)-set(d.date)),'unexpected',sorted(set(d.date)-set(exp)))
print('percentile order broken',(~((d.p1<=d.p25)&(d.p25<=d.sofr)&(d.sofr<=d.p75)&(d.p75<=d.p99))).sum(),'| flagged revised',(x['Revision Indicator (Y/N)'].astype(str).str.upper()=='Y').sum())
for y,g in d.groupby(d.date.dt.year): print(y,len(g),hashlib.sha256(''.join(f"{r.date:%Y-%m-%d},{r.sofr:.2f},{r.p1:.2f},{r.p25:.2f},{r.p75:.2f},{r.p99:.2f},{r.volume_bn:.0f};" for r in g.itertuples()).encode()).hexdigest()[:16])
d.to_csv(sys.argv[2]+'/sofr_official.csv',index=False)
