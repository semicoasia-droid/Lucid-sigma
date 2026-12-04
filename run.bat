@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Lucid-sigma
set PYTHONIOENCODING=utf-8
echo.
echo  Lucid-sigma 를 준비하고 있습니다...
echo.

rem 1) 파이썬 환경 폴더가 없으면 만든다
if not exist ".venv\Scripts\python.exe" (
  echo  [1/2] 처음 실행 - 파이썬 환경을 만드는 중입니다...
  python -m venv .venv
  if errorlevel 1 goto nopython
)

rem 2) 필요한 프로그램이 실제로 설치되어 있는지 확인하고, 없으면 설치한다 (중간에 끊겼어도 다시 설치)
".venv\Scripts\python.exe" -c "import streamlit, pandas, yfinance, plotly, bs4" >nul 2>&1
if errorlevel 1 (
  echo  [2/2] 필요한 프로그램을 설치하는 중입니다. 처음 한 번만 3~5분 걸려요. 창을 닫지 마세요...
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failinstall
)

rem 3) 실행
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failrun
goto end

:nopython
echo.
echo  [오류] 파이썬을 찾지 못했습니다.
echo  https://www.python.org/downloads/ 에서 파이썬을 설치할 때 "Add python.exe to PATH" 를 체크하고 다시 실행하세요.
pause
goto end

:failinstall
echo.
echo  [오류] 프로그램 설치에 실패했습니다. 인터넷 연결을 확인하고 다시 실행해 주세요.
echo  계속 실패하면 이 창을 캡처해서 보내 주세요.
pause
goto end

:failrun
echo.
echo  [오류] 실행 중 문제가 생겼습니다. 이 창을 캡처해서 보내 주세요.
pause

:end
