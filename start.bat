@echo off
cd /d "%~dp0"
python butler.py
if errorlevel 1 pause
