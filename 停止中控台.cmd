@echo off
rem Stop the services this folder started (only the ones it recorded).
chcp 65001 >nul
cd /d "%~dp0"
python start.py --stop
pause
