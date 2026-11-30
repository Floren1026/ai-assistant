@echo off
title Just A Rather Very Intelligent System
setlocal
set "PATH=%~dp0.vtuber-tools;%PATH%"
cd /d "%~dp0vtuber"
".venv\Scripts\python.exe" "..\run-jarvis.py"
if errorlevel 1 pause
