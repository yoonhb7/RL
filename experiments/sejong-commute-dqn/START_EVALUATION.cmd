@echo off
setlocal
pushd "%~dp0"
if /i "%~1"=="--legacy" goto legacy
set "FIELD=..\..\work\sejong-explicit-sensors-20261205"
if /i "%~1"=="--run" goto field_run
if exist "%FIELD%\evaluation.csv" goto field_open
if /i "%~1"=="--open-only" goto failed
:field_run
set "FIELD=..\..\work\sejong-observable-%RANDOM%-%RANDOM%"
python -X utf8 run.py benchmark --episodes 48 --train-seeds 42 43 44 --demand-seeds 7301 7302 7303 --workers 6 --out "%FIELD%"
if errorlevel 1 goto failed
:field_open
start "" "%FIELD%\evaluation.csv"
goto finish

:legacy
shift
set "CURRENT=%CD%\results\time-of-day-performance-cits-202610\evaluation.html"
set "REPORT=%CURRENT%"
if not exist "%REPORT%" set "REPORT=%CD%\results\time-of-day-performance\evaluation.html"
if /i "%~1"=="--open-only" goto open_only
if /i "%~1"=="--run" goto evaluate
if not exist "%REPORT%" goto evaluate
start "" "%REPORT%"
choice /C RQ /N /M "[R] Run the evaluation again  [Q] Close: "
if errorlevel 2 goto finish

:evaluate
set "REPORT=%CURRENT%"
python -X utf8 time_of_day_evaluation.py
if errorlevel 1 goto failed

:open_only
if not exist "%REPORT%" goto failed
start "" "%REPORT%"

:finish
popd
exit /b 0

:failed
echo Evaluation report could not be opened or regenerated.
if /i not "%~1"=="--open-only" pause
popd
exit /b 1
