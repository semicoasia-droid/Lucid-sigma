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
title Lucid-sigma
echo.
echo  Lucid-sigma 를 준비하고 있습니다...
echo.
if not exist "%PY%" (
  echo  [1/2] 처음 실행 - 파이썬 환경을 만드는 중입니다...
  python -m venv "%VENV%"
  if errorlevel 1 goto nopython
)
"%PY%" -c "import streamlit, pandas, yfinance, plotly, bs4" >nul 2>&1
if errorlevel 1 (
  echo  [2/2] 필요한 프로그램을 설치하는 중입니다. 처음 한 번만 3~5분 걸려요. 창을 닫지 마세요...
  "%PY%" -m pip install --upgrade pip
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto failinstall
)
:found
title Lucid-sigma
"%PY%" launch.py
if errorlevel 1 goto failrun
goto end

:nopython
echo.
echo  [오류] 파이썬을 찾지 못했습니다.
echo  https://www.python.org/downloads/ 에서 설치할 때 "Add python.exe to PATH" 를 체크하고 다시 실행하세요.
pause
goto end

:failinstall
echo.
echo  [오류] 프로그램 설치에 실패했습니다. 인터넷 연결을 확인하고 run.bat 을 다시 실행해 주세요.
echo  계속 실패하면 이 창을 캡처해서 보내 주세요.
pause
goto end

:failrun
echo.
echo  [오류] 실행 중 문제가 생겼습니다. 이 창을 캡처해서 보내 주세요.
pause

:end
