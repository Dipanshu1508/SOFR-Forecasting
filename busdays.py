"""SOFR business-day calendar (days on which the NY Fed publishes a SOFR value)."""
import datetime as dt, holidays
_GF=holidays.financial_holidays('NYSE',years=range(2023,2036))
_FED=holidays.US(years=range(2023,2036))
FED={'New Year','Martin Luther','Washington','Memorial','Juneteenth','Independence','Labor','Columbus','Veterans','Thanksgiving','Christmas'}
HOL={d for d,n in _FED.items() if any(k in n for k in FED)}|{d for d,n in _GF.items() if 'Good Friday' in n}
# Veterans Day 2023 fell on a Saturday; the Fed does not observe it on Friday and SOFR was published for 10 Nov.
# Checked 31 Dec 2026: from 1 Jun 2023 to 30 Dec 2026 this equals the weekdays missing from the NY Fed SOFR API.
HOL-={dt.date(2023,11,10)}
def is_bd(d): return d.weekday()<5 and d not in HOL
def bd_ahead(a,b):
    """Business days from a (report date) to b; negative if b is before a."""
    s=1 if b>=a else -1; n=0; d=a
    while d!=b:
        d+=dt.timedelta(s)
        if is_bd(d) : n+=s
    return n
