@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
rem 파이썬 환경 찾기: 이 폴더의 .venv 가 정상이면 그것을, 아니면 OneDrive 밖(이 PC의 AppData)에 만든 환경을 쓴다.
rem (OneDrive 폴더 안에 설치하면 동기화가 파일을 잠가 설치가 중간에 실패하기 때문)
set "PY=.venv\Scripts\python.exe"
if exist "%PY%" "%PY%" -c "import streamlit, pandas, yfinance, plotly, bs4" >nul 2>&1 && goto found
set "VENV=%LOCALAPPDATA%\Lucid-sigma\venv"
set "PY=%VENV%\Scripts\python.exe"
if not exist "%PY%" (
  echo  먼저 run.bat 을 한 번 실행해서 프로그램을 설치해 주세요.
  pause
  exit /b 1
)
:found
title Lucid-sigma - Deep Scan (about 900 tickers, 5-8 min)
"%PY%" -W ignore -m bottomfinder.deepscan %*
pause
