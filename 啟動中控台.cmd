@echo off
rem Start the console (first run installs into this folder). Close this window or run the stop file to stop.
chcp 65001 >nul
cd /d "%~dp0"
python start.py %*
if errorlevel 1 pause
