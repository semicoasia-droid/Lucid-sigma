@echo off
cd /d "%~dp0"
title Lucid-sigma - Scan
set PYTHONIOENCODING=utf-8
".venv\Scripts\python.exe" -W ignore scan.py %*
pause
