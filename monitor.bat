@echo off
cd /d "%~dp0"
title Lucid-sigma - Live Monitor
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -W ignore monitor.py %*
pause
