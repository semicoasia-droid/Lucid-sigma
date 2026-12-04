@echo off
cd /d "%~dp0"
title Lucid-sigma - Deep Scan (about 900 tickers, 5-8 min)
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -W ignore -m bottomfinder.deepscan %*
pause
