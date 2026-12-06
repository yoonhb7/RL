@echo off
setlocal
pushd "%~dp0"
chcp 65001 >nul
if exist "%USERPROFILE%\miniconda3\envs\yooniverse\Library\bin\vcomp140.dll" (
    set "PATH=%USERPROFILE%\miniconda3\envs\yooniverse\Library\bin;%PATH%"
)
python -X utf8 field_study.py menu
if errorlevel 1 pause
popd
exit /b 0
