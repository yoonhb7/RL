@echo off
setlocal
pushd "%~dp0"
chcp 65001 >nul
if exist "%USERPROFILE%\miniconda3\envs\yooniverse\Library\bin\vcomp140.dll" (
    set "PATH=%USERPROFILE%\miniconda3\envs\yooniverse\Library\bin;%PATH%"
)
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -X utf8 dqn_v2_study.py menu
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        python -X utf8 dqn_v2_study.py menu
    ) else (
        py -3 -X utf8 dqn_v2_study.py menu
    )
)
if errorlevel 1 pause
popd
exit /b 0
