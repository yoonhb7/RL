@echo off
setlocal
pushd "%~dp0"
set "REPORT=%CD%\results\time-of-day-performance\evaluation.html"
if /i "%~1"=="--open-only" goto open_only
if /i "%~1"=="--run" goto evaluate
if not exist "%REPORT%" goto evaluate
start "" "%REPORT%"
choice /C RQ /N /M "[R] Run the evaluation again  [Q] Close: "
if errorlevel 2 goto finish

:evaluate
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
