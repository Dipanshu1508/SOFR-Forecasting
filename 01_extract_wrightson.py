"""Extract every row of the Wrightson rates table with a red/black flag per cell.
Text PDFs: the font colour. Image-only PDFs: tesseract words + pixel colour,
cross-checked with data/manual_transcription.csv (read by eye from the page).
Usage: python 01_extract_wrightson.py <pdf_dir> <out_dir>"""
import hashlib,sys,re,glob,os,io,datetime as dt
import pymupdf,pandas as pd,numpy as np
from PIL import Image
import subprocess,tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from busdays import is_bd,bd_ahead
COLS=['fed_funds','obfr','sofr','tgcr','bgcr','gcf_tsy','gcf_mbs','vol_ff','vol_tgcr','vol_dvp','on_rrp','tsy_issuance']
RED={0x990000,0xc00000}
MON={m:i+1 for i,m in enumerate('Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split())}
DATE=re.compile(r'^(\d{1,2})-([A-Z][a-z]{2})$')
def text_words(pg):
    out=[]
    for b in pg.get_text('rawdict')['blocks']:
        for l in b.get('lines',[]):
            for s in l['spans']:
                cur=None
                for c in s['chars']+[None]:
                    if c is None or c['c'].isspace():
                        if cur: out.append(cur); cur=None
                        continue
                    x0,y0,x1,y1=c['bbox']
                    if cur is None: cur=dict(t='',x0=x0,y0=y0,x1=x1,y1=y1,red=s['color'] in RED)
                    cur['t']+=c['c']; cur['x1']=x1
    # Some 2026 PDFs draw each glyph twice, about 1pt apart. Keep one copy.
    keep=[]
    for w in out:
        if not any(k['t']==w['t'] and abs(k['x0']-w['x0'])<1 and abs(k['y0']-w['y0'])<3 for k in keep): keep.append(w)
    return keep
def ocr_words(pg,z=4):
    pm=pg.get_pixmap(matrix=pymupdf.Matrix(z,z)); im=Image.open(io.BytesIO(pm.tobytes('png'))).convert('RGB'); a=np.asarray(im).astype(int)
    with tempfile.NamedTemporaryFile(suffix='.png') as f:
        im.save(f.name)
        r=subprocess.run(['tesseract',f.name,'-','--psm','6','tsv'],capture_output=True,text=True).stdout
    out=[]
    for ln in r.splitlines()[1:]:
        q=ln.split('\t')
        if len(q)<12 or not q[11].strip(): continue
        x,y,w,h=map(int,q[6:10]); c=a[y:y+h,x:x+w].reshape(-1,3)
        ink=c[c.sum(1)<500]; red=len(ink)>0 and ((ink[:,0]-ink[:,1:].max(1))>50).mean()>.4
        out.append(dict(t=q[11].strip(),x0=x/z,y0=y/z,x1=(x+w)/z,y1=(y+h)/z,red=bool(red)))
    return out
def num(t):
    t=t.replace(',','').replace('−','-').replace('–','-').replace('—','-')
    if re.fullmatch(r'[-~_.]*',t): return None
    try: return float(t)
    except ValueError: return 'BAD'
def main(pdfs,out):
    rows=[];reports=[];issues=[]
    seen={}
    for f in sorted(glob.glob(pdfs+'/*.pdf')):
        m=re.search(r'_(\d{2})(\d{2})(\d{4})(?:_\d+)?\.pdf$',f); rd=dt.date(int(m[3]),int(m[2]),int(m[1]))
        md=hashlib.md5(open(f,'rb').read()).hexdigest()
        if rd in seen: issues.append((rd,'duplicate file '+('(identical) ignored' if seen[rd]==md else '(DIFFERENT CONTENT) ignored'),os.path.basename(f).split('-',1)[1])); continue
        seen[rd]=md; d=pymupdf.open(f); txt=''.join(p.get_text() for p in d); meth='text+font colour' if len(txt)>500 else 'OCR+pixel colour'
        W=[text_words(p) if len(txt)>500 else ocr_words(p) for p in d]
        t=re.search(r'Forecasts for ([A-Z][a-z]+ \d+, \d{4})',txt); h=re.search(r'\n((?:Mon|Tue|Wed|Thu|Fri), [A-Z][a-z]{2} \d+, \d{4})',txt)
        title=dt.datetime.strptime(t[1],'%B %d, %Y').date() if t else None
        head=dt.datetime.strptime(h[1],'%a, %b %d, %Y').date() if h else None
        fn=re.search(r'lowest (\d+)% of cleared',txt.replace('\n',' '))
        if title and title!=rd: issues.append((rd,'title date differs from file name',str(title)))
        if head and head!=rd: issues.append((rd,'header date differs from file name/title',str(head)))
        # Column centres come from a full (12-value) row in this report's own table.
        recs=[]
        for pi,ws in enumerate(W):
            for w in ws:
                k=DATE.match(w['t'])
                if not k or k[2] not in MON: continue
                yc=(w['y0']+w['y1'])/2
                line=sorted([v for v in ws if abs((v['y0']+v['y1'])/2-yc)<3.5 and v['x0']>w['x1']-1],key=lambda v:v['x0'])
                dow=[v['t'] for v in ws if abs((v['y0']+v['y1'])/2-yc)<3.5 and v['x1']<=w['x0']+1]
                if not dow or dow[-1] not in ('Mon','Tue','Wed','Thu','Fri'):
                    if len(line)>=10: issues.append((rd,'row dropped: weekday label unreadable',w['t']))
                    continue  # otherwise a chart axis label, not a table row
                recs.append((pi,k,dow[-1] if dow else '',line))
        full=[l for *_,l in recs if len(l)==12]
        if not full: issues.append((rd,'no complete row; column positions unknown','')); continue
        cen=np.median([[ (v['x0']+v['x1'])/2 for v in l] for l in full],axis=0)
        n=0
        for pi,k,dow,line in recs:
            y=rd.year; mo=MON[k[2]]
            if mo-rd.month>6: y-=1
            if rd.month-mo>6: y+=1
            td=dt.date(y,mo,int(k[1])); r=dict(report_date=rd,target_date=td,page=pi+1,method=meth)
            if dow!=td.strftime('%a'): issues.append((rd,'weekday label mismatch',f'{td} {dow}'))
            for v in line:
                j=int(np.argmin(abs(cen-(v['x0']+v['x1'])/2))); x=num(v['t'])
                if x=='BAD': issues.append((rd,'unparsed cell',f"{td} {COLS[j]} {v['t']}")); x=None
                r[COLS[j]]=x; r[COLS[j]+'_red']=v['red']
            if len(line)!=12: issues.append((rd,'row has %d cells, expected 12'%len(line),str(td)))
            r['bdays_ahead']=bd_ahead(rd,td); r['cal_days_ahead']=(td-rd).days; r['target_is_sofr_day']=is_bd(td); rows.append(r); n+=1
        reports.append(dict(report_date=rd,file=os.path.basename(f).split('-',1)[1],method=meth,rows=n,title_date=title,header_date=head,dvp_trim_pct=fn[1] if fn else None,pdf_saved_raw=d.metadata['creationDate']))
    D=pd.DataFrame(rows)
    man=os.path.join(out,'manual_transcription.csv')
    if os.path.exists(man):
        M=pd.read_csv(man); chk=[]
        for q in M.itertuples():
            a,b=dt.date.fromisoformat(q.report_date),dt.date.fromisoformat(q.target_date); ix=D.index[(D.report_date==a)&(D.target_date==b)]
            for c in COLS:
                v=getattr(q,c); v=None if pd.isna(v) else v; o=D.at[ix[0],c] if len(ix) else None; o=None if pd.isna(o) else o
                if v is not None or o is not None: chk.append((a,b,c,v,o,v==o))
                if len(ix): D.at[ix[0],c]=v
            if not len(ix):   # OCR missed the row: add it from the by-eye transcription
                D.loc[len(D)]={**{c:None for c in D.columns},'report_date':a,'target_date':b,'method':'OCR+pixel colour','bdays_ahead':bd_ahead(a,b),'cal_days_ahead':(b-a).days,'target_is_sofr_day':is_bd(b),**{c:(None if pd.isna(getattr(q,c)) else getattr(q,c)) for c in COLS}}
                ix=D.index[-1:]; issues.append((a,'row missed by OCR, taken from by-eye reading',str(b)))
            if len(ix):
                k=ix[0]; act=q.actual
                for c in COLS: D.at[k,c+'_red']=(act==0) if c not in('gcf_tsy','gcf_mbs','on_rrp','vol_ff','vol_tgcr','vol_dvp') else (act==0 and q.prior==0 and not c.startswith('vol'))
        C=pd.DataFrame(chk,columns=['report_date','target_date','column','by_eye','ocr','agree']); C.to_csv(out+'/../checks/ocr_vs_by_eye.csv',index=False)
        print('OCR vs by-eye, share agreeing:'); print(C.groupby('column').agree.agg(['mean','size']))
        issues=[i for i in issues if not (i[0] in set(C.report_date) and i[1] in('unparsed cell',) or i[1].startswith('row has') and i[0] in set(C.report_date))]
        D['method']=D.method.replace('OCR+pixel colour','read by eye, OCR checked')
    D=D.sort_values(['report_date','target_date'])
    for a in ['report_date','target_date']: D[a]=pd.to_datetime(D[a])
    D.to_csv(out+'/wrightson_table_all_rows.csv',index=False)
    for r in reports: r['method']=r['method'].replace('OCR+pixel colour','read by eye, OCR checked')
    pd.DataFrame(reports).sort_values('report_date').to_csv(out+'/wrightson_reports.csv',index=False)
    F=D[(D.sofr_red==True)&D.sofr.notna()].copy()
    F.to_csv(out+'/wrightson_sofr_forecasts.csv',index=False)
    pd.DataFrame(issues,columns=['report_date','issue','detail']).to_csv(out+'/extraction_issues.csv',index=False)
    print(pd.DataFrame(reports).sort_values('report_date').drop(columns=['file']).to_string()); print(pd.DataFrame(issues).to_string()); print(len(D),len(F))
if __name__=='__main__': main(*sys.argv[1:3])
