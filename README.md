# SOFR Forecaster

## Start (Windows)
1. Unzip the folder somewhere permanent, for example Documents.
2. Double-click "Start SOFR Forecaster.bat". The first start installs what it needs and takes a few minutes. Python 3.11 or newer is required.
3. The program opens in its own window. Keep the small black window open; closing it stops the program.

On Mac or Linux run ./start.sh

## Moving from the first version
Unzip this version into a new folder and use it instead of the old one. The forecasts saved on 31 December 2026 are already in its record. If you made others with the old version, copy the old data/forecast_log.csv into the new data folder and delete data/ledger.jsonl before the first update.

## Use
- "Update forecast" downloads the official data, retrains the model and makes today's forecast (2 to 5 minutes).
- The forecast always uses only what was public by 7:00 a.m. New York time, even if you press the button later.
- "Update by itself at 7:00 a.m." does this for you on business days, while the program is open and the computer is awake.
- If a source cannot be reached, the program says so and keeps the last good forecast.

## Good to know
- Everything runs on your computer. It connects only to the New York Fed, FRED, Treasury (Fiscal Data and TreasuryDirect) and OFR.
- Your prediction record is data/ledger.jsonl. Back it up. The first forecast for a day is the one scored; reruns are kept but not scored, and a forecast made after its SOFR was published is never scored. `python code/55_ledger.py verify` checks that no saved line was changed.
- Typeface: Archivo, SIL Open Font License (app/static/archivo-LICENSE.txt).
- Fed meeting dates are typed into code/20_features.py up to January 2028. Check them once a year.
- The model code is in code/. code/21_leak_test.py checks for look-ahead and code/40_evaluate.py holds the test design; both are for reference.
