@echo off
setlocal
cd /d "%~dp0"
set "MODEL=%~1"
if not defined MODEL if exist "..\..\work\sejong-explicit-sensors-20261205\double-42\model.pt" set "MODEL=..\..\work\sejong-explicit-sensors-20261205\double-42\model.pt"
if defined MODEL (
    python run.py view --model "%MODEL%" --period pm --warmup 300 --duration 3600
) else (
    python run.py view --policy rule --period pm --warmup 300 --duration 3600
)
if errorlevel 1 pause
