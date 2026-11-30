@echo off
setlocal
cd /d "%~dp0"
set "MODEL=%~1"
if not defined MODEL set "MODEL=results\commute-v1\double-A-42\model.pt"
python run.py view --model "%MODEL%" --period pm --volume 5220 --pattern burst --warmup 300 --duration 3600
if errorlevel 1 pause
