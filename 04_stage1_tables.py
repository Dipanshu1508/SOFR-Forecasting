"""Policy-rate table, source catalogue, missing reports, doubtful values, sample-size facts. Usage: 04_stage1_tables.py <data_dir>"""
import sys,os,pandas as pd,datetime as dt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from busdays import is_bd
o=sys.argv[1]
# Change points read from FRED (IORB, RRPONTSYAWARD) on 31 Dec 2026; effective dates agree with the NY Fed EFFR target-range history.
P=[('2023-05-25',5.15,5.05,''),('2023-07-27',5.40,5.30,'2023-07-26'),('2024-09-19',4.90,4.80,'2024-09-18'),('2024-11-08',4.65,4.55,'2024-11-07'),('2024-12-19',4.40,4.25,'2024-12-18'),('2025-09-18',4.15,4.00,'2025-09-17'),('2025-10-30',3.90,3.75,'2025-10-29'),('2025-12-11',3.65,3.50,'2025-12-10'),('2026-09-17',3.90,3.75,'2026-09-16'),('2026-12-10',4.15,4.00,'2026-12-09')]
ver={'2025-10-29','2025-12-10','2026-12-09'}
pd.DataFrame([(a,b,c,d,'announcement date confirmed in Fed document' if d in ver else ('window start; rate already in force' if not d else 'announcement date assumed = day before effective date')) for a,b,c,d in P],columns=['effective_date','iorb','on_rrp_rate','announced_2pm_ET','note']).to_csv(o+'/policy_rates.csv',index=False)
C=[ # source, series, access, history seen, publication time, lag rule at a pre-8:00 ET cutoff on day T, basis for time, status, caveat
('NY Fed Markets API','SOFR rate, 1/25/75/99 percentiles, volume','markets.newyorkfed.org/api/rates/secured/sofr','2023-06-01 to 2026-12-30','about 8:00 ET next business day; possible same-day revision about 14:30 ET','use value dates up to T-2','NY Fed page','HAVE (your SOFR.xlsx, identical to the API)','API shows final values; no revision flags in window'),
('NY Fed Markets API','TGCR, BGCR rate, percentiles, volume','.../secured/tgcr and /bgcr','2023-06-01 to 2026-12-30','about 8:00 ET next business day','up to T-2','OFR page on NY Fed rates','DOWNLOADED and used','components of SOFR'),
('NY Fed Markets API','EFFR, OBFR, percentiles, volume, target range','.../unsecured/effr and /obfr','2023-06-01 to 2026-12-30','about 9:00 ET next business day','up to T-2','NY Fed page','DOWNLOADED and tested; EFFR removed because it hurt development accuracy; OBFR not used',''),
('NY Fed Markets API','Standing repo / SRF take-up, every operation','/api/rp/results (Repo)','2023-06-01 to 2026-12-31, 1,292 operations','after each operation: morning closes 8:30 ET, afternoon closes 13:45 ET','operations up to T-1','API timestamps','DOWNLOADED and used','two operations daily since 26 Jun 2025; aggregate cap removed 11 Dec 2025: regime breaks'),
('NY Fed Markets API','ON RRP take-up','/api/rp/reverserepo','2023-06-01 to 2026-12-30, 900 operations','early afternoon same day','up to T-1','assumed; using T-1 at 7:00 is safe either way','DOWNLOADED and used','near zero since late 2025, so little signal recently'),
('Federal Reserve / FRED','IORB','FRED IORB','2023-05-25 to 2026-12-31','changes announced 14:00 ET on FOMC day, effective next day','known from the day after announcement','Fed implementation notes','HAVE (change points)',''),
('Federal Reserve / FRED','ON RRP award rate','FRED RRPONTSYAWARD','2023-05-25 to 2026-12-30','as IORB','as IORB','FRED','HAVE (change points)',''),
('Federal Reserve H.4.1','Reserve balances and Fed assets, Wednesday level','FRED WRBWFRBL, WALCL, WLRRAFOIAL','2023-05-31 to 2026-12-23, 187 weeks','Thursday about 16:30 ET for the week ended Wednesday; later in holiday weeks','from the business day after release','H.4.1 page','DOWNLOADED and used','FRED shows latest values, not first-published ones'),
('Federal Reserve H.4.1','Treasury General Account, Wednesday level','FRED WDTGAL','2023-05-31 to 2026-12-23, 187 weeks','as above','as above','H.4.1 page','DOWNLOADED and used',''),
('Treasury Daily Treasury Statement','TGA closing balance, daily','api.fiscaldata.treasury.gov operating_cash_balance','2023-06-01 to 2026-12-29','by 16:00 ET next business day','balances up to T-2','Treasury page','DOWNLOADED and used','the closing balance is stored in the field named open_today_bal'),
('Treasury Daily Treasury Statement','Daily issues and redemptions by security type','public_debt_transactions','latest 2026-12-29','by 16:00 ET next business day','up to T-2','Treasury page','DOWNLOADED and used','realised flows, not a forward calendar'),
('Treasury auctions','Bill and coupon announcement, auction, issue dates and sizes','fiscaldata auctions_query','437 records issued since 2023-06-01, but nothing after 2026-10-30','at announcement and auction','usable from the day after announcement','API fields','NOT USED: stale feed','TreasuryDirect used instead'),
('TreasuryDirect','Announced and auctioned securities','treasurydirect.gov/TA_WS/securities','all securities issued since Jan 2023 or maturing since May 2023','as above','as above','API fields','DOWNLOADED and used',''),
('OFR Short-term Funding Monitor','GCF repo rates (one series tested)','data.financialresearch.gov/v1/series','2023-05-01 to 2026-12-29','about 15:00 ET; one-day lag for cleared repo, two for tri-party','cleared up to T-2, tri-party up to T-3','OFR documentation','DOWNLOADED and used',''),
('Federal Reserve H.15 / FRED','4-week bill yield','FRED DTB4WK','2023-05-25 to 2026-12-29','about 16:15 ET','up to T-2','H.15 page; next-day FRED posting assumed','DOWNLOADED and used',''),
('NY Fed primary dealer statistics','Dealer Treasury positions and financing, weekly','/api/pd','Treasury net position, 2013 to 2026-12-16','weekly, with about a one-week lag','8 business days after the report date','from memory; the 8-day lag is deliberately cautious','DOWNLOADED and used','first-published values not available'),
('Wrightson ICAP Overnight Funding Monitor','SOFR, TGCR, GCF, ON RRP and issuance forecasts','your PDFs','41 reports: 39 from the first business day of a month, 2 from the second (2 Jun 2023, 2 Apr 2024)','before 8:00 ET on the report date (inferred: the prior day SOFR is still a red estimate in all 41)','usable on report date T','inference','HAVE','41 origins only; benchmark and one feature source'),
('DTCC','GCF Repo Index (GC Treasury rate, same-day)','dtcc.com','none','about 15:30 ET same day','T-1 would be usable','DTCC fact sheet','NOT OBTAINED: site not on the allowed list; history depth unknown','freshest public GC rate; OFR version differs by about 2 bp on average so it was not substituted'),
('Broker screens','GC repo pre-open and opening quotes','Bloomberg, Tradeweb, BrokerTec, ICAP','none','live from about 7:00 ET','T itself','NY Fed Liberty Street post says intraday GC data are not public','NOT OBTAINED: paid','needs your own export'),
('CBOE via FRED','VIX','FRED VIXCLS','2023-05-01 onward','next day','up to T-2','FRED','DOWNLOADED and used',''),
('CME Group','Term SOFR','cmegroup.com','none','about 5:00 CT','-','from memory','NOT OBTAINED','page asks for a login and limits use to licensed parties'),
('CME Group','1-month SOFR and fed funds futures settlements','cmegroup.com','none','evening after close','-','from memory','NOT OBTAINED','no free daily history found on the page visited; needs a licence or your own export'),
]
pd.DataFrame(C,columns=['source','series','access','history_seen','publication_time','lag_rule_for_7am_ET_forecast_on_day_T','basis_for_time','status','caveat']).to_csv(o+'/source_catalogue.csv',index=False)
R=pd.read_csv(o+'/wrightson_reports.csv',parse_dates=['report_date']); have=set(R.report_date.dt.date)
fb=[]; 
for m in pd.period_range('2023-06','2026-12',freq='M'):
    d=m.start_time.date()
    while not is_bd(d): d+=dt.timedelta(1)
    fb.append(d)
bd=[d.date() for d in pd.date_range('2023-06-01','2026-12-23') if is_bd(d.date())]
M=pd.DataFrame({'business_day':bd}); M['month']=[str(d)[:7] for d in bd]; M['first_business_day']=[d in fb for d in bd]; M['report_received']=[d in have for d in bd]; M.to_csv(o+'/report_coverage.csv',index=False)
mm=[m for m in M.month.unique() if not M[(M.month==m)].report_received.any()]
print('months without any report',mm,'| reports not on first business day',sorted(have-set(fb)),'| business days covered',M.report_received.sum(),'of',len(M))
D=pd.read_csv(o+'/wrightson_table_all_rows.csv',parse_dates=['report_date','target_date'])
q=[('2024-08-01','header says Fri 2 Aug 2024; title, file name and table say 1 Aug','treated as 1 Aug'),('2025-04-01','header says Tue 15 Apr 2025; title, file name and text say 1 Apr','treated as 1 Apr'),('2024-09-03','printed 2 Sep 2024 (Labor Day), a day before its report date','treated as 3 Sep; two business-day-ahead estimates sit before the report date (30 Aug, and the holiday 2 Sep)'),('2026-12-01','sent twice; files are identical','second copy ignored')]
for r in R[R.method.str.startswith('read')].report_date.dt.date: q.append((str(r),'no text layer in PDF','read by eye and compared with OCR; OCR differences were dropped decimal points, unreadable cells or single-character misreads'))
for r in D[(D.sofr_red==False)&(~D.target_is_sofr_day.astype(bool))].itertuples(): q.append((str(r.report_date.date()),f'black SOFR value on {r.target_date.date()}, a day with no official SOFR','carried forward by Wrightson; not used as an actual'))
n=((D.sofr_red==True)&~D.target_is_sofr_day.astype(bool)).sum(); q.append(('all',f'{n} red forecasts fall on days with no official SOFR','kept in the file, marked target_is_sofr_day=False, excluded from scoring'))
pd.DataFrame(q,columns=['report_date','issue','treatment']).to_csv(o+'/doubtful_values.csv',index=False); print(pd.DataFrame(q).to_string())
# sample-size facts, development period only (hold-out not inspected)
S=pd.read_csv(o+'/sofr_official.csv',parse_dates=['date']); H=pd.Timestamp('2026-06-24'); pr=pd.read_csv(o+'/policy_rates.csv',parse_dates=['effective_date'])
S=pd.merge_asof(S,pr[['effective_date','iorb']],left_on='date',right_on='effective_date'); S['spr']=((S.sofr-S.iorb)*100).round(1); X=S[S.date<H]
print('dev days',len(X),'holdout days',len(S)-len(X),'| one-day rises >5bp',(X.spr.diff()>5).sum(),'| five-day rises >5bp',(X.spr.diff(5)>5).sum(),'| dev spread range',X.spr.min(),X.spr.max(),'| reports in holdout',[str(d) for d in sorted(have) if pd.Timestamp(d)>=H])
