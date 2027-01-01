"""Independent checks: (1) rendered pixel colour of every SOFR cell in the text PDFs vs the font-colour flag;
(2) side-by-side images for by-eye review; (3) structure tests. Usage: 02_verify_wrightson.py <pdf_dir> <data_dir> <checks_dir>"""
import sys,glob,io,os,importlib.util
import pandas as pd,numpy as np,pymupdf
from PIL import Image,ImageDraw,ImageFont
h=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,h)
s=importlib.util.spec_from_file_location('e',h+'/01_extract_wrightson.py');e=importlib.util.module_from_spec(s);s.loader.exec_module(e)
pd_,dd,cd=sys.argv[1:4]
D=pd.read_csv(dd+'/wrightson_table_all_rows.csv',parse_dates=['report_date','target_date'])
res=[]
for rd,g in D[D.method.str.startswith('text')].groupby('report_date'):
    d=pymupdf.open(glob.glob(f"{pd_}/*_{rd:%d%m%Y}*.pdf")[0])
    for pg,gg in g.groupby(g.page.astype(int)):
        p=d[int(pg)-1]; W=e.text_words(p); z=5
        im=np.asarray(Image.open(io.BytesIO(p.get_pixmap(matrix=pymupdf.Matrix(z,z)).tobytes('png'))).convert('RGB')).astype(int)
        for r in gg.itertuples():
            lab=f"{r.target_date.day}-{r.target_date:%b}"; w=[x for x in W if x['t']==lab][0]; y=(w['y0']+w['y1'])/2
            c=sorted([x for x in W if abs((x['y0']+x['y1'])/2-y)<3.5 and x['x0']>w['x1']-1],key=lambda x:x['x0'])[2]
            a=im[int(c['y0']*z):int(c['y1']*z),int(c['x0']*z):int(c['x1']*z)].reshape(-1,3); ink=a[a.sum(1)<450]
            res.append((rd,r.target_date,r.sofr,r.sofr_red,bool(((ink[:,0]-ink[:,1:].max(1))>50).mean()>.5)))
R=pd.DataFrame(res,columns=['report_date','target_date','sofr','font_red','pixel_red']); R['agree']=R.font_red==R.pixel_red
R.to_csv(cd+'/colour_check.csv',index=False); print('pixel vs font colour: cells',len(R),'agree',R.agree.sum())
def side(k,out):
    rd=pd.Timestamp(k); g=D[D.report_date==rd]; d=pymupdf.open(glob.glob(f"{pd_}/*_{rd:%d%m%Y}*.pdf")[0]); pg=int(g.page.mode()[0]); p=d[pg-1]; gg=g[g.page==pg]
    ys=[w for w in e.text_words(p) if e.DATE.match(w['t'])]; y0=min(w['y0'] for w in ys)-60; y1=max(w['y1'] for w in ys)+6
    L=Image.open(io.BytesIO(p.get_pixmap(matrix=pymupdf.Matrix(2,2),clip=pymupdf.Rect(30,y0,580,y1)).tobytes('png'))).convert('RGB')
    C=Image.new('RGB',(L.width+620,L.height),'white'); C.paste(L,(0,0)); dr=ImageDraw.Draw(C); F=ImageFont.load_default(17)
    dr.text((L.width+20,10),f'EXTRACTED {k}  (sofr tgcr gcf rrp issuance)',fill='black',font=F)
    for r in gg.itertuples():
        w=[x for x in ys if x['t']==f"{r.target_date.day}-{r.target_date:%b}"][0]; y=(w['y0']-y0)*2-3; x=L.width+20
        dr.text((x,y),f"{r.target_date:%d-%b-%y}",fill='black',font=F)
        for j,c in enumerate(['sofr','tgcr','gcf_tsy','on_rrp','tsy_issuance']):
            v=getattr(r,c); dr.text((x+120+j*90,y),'--' if pd.isna(v) else f'{v:g}',fill=(170,0,0) if getattr(r,c+'_red') else 'black',font=F)
    C.save(out)
for k in ['2023-08-01','2024-10-01','2025-04-01','2026-06-01','2023-06-02','2026-01-02','2026-08-03','2026-11-02']: side(k,f'{cd}/visual_{k}.png')
F=D[D.sofr_red==True]
print('rows per report with T-1 red:',D[(D.bdays_ahead==-1)].sofr_red.value_counts().to_dict())
print('all rows after report date red:',D[D.target_date>=D.report_date].sofr_red.all(),'| dup keys:',D.duplicated(['report_date','target_date']).sum())
print('black rows that are ahead of T-1:',((D.sofr_red==False)&(D.bdays_ahead>=-1)).sum())
print('non-publication target days:',F[~F.target_is_sofr_day].target_date.dt.date.astype(str).tolist())
print(F.groupby('bdays_ahead').size().to_dict())
Q=D[(D.report_date==D.target_date)]; print('same-day rows',len(Q)); 
a=D[D.sofr_red==False]; print('{'+','.join(f'"{r.target_date:%Y-%m-%d}|{r.report_date:%Y%m%d}":[{r.sofr},{r.tgcr},{r.vol_tgcr:.0f},{r.on_rrp}]' for r in a.itertuples())+'}')
print(D[['sofr','tgcr','gcf_tsy','on_rrp','tsy_issuance']].describe().loc[['min','max']])
