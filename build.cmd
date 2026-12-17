@echo off
setlocal
if "%~1"=="" (
  echo Usage: build.cmd "D:\Games\WA2" [--baseline] [--pilot]
  exit /b 2
)
set "GAME=%~f1"
cd /d "%~dp0"
set "PYTHONPATH="
set "PYTHONHOME="
set "VENV=.venv\Scripts\python.exe"
if exist "%VENV%" goto ready
py -3.12 -m venv .venv
if errorlevel 1 python -m venv .venv
if errorlevel 1 exit /b 1
:ready
"%VENV%" -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 else 'Install CPython 3.12 x64 and recreate .venv.')" || exit /b 1
"%VENV%" -X utf8 build.py "%GAME%" --check || exit /b 1
"%VENV%" -m pip install -r requirements.txt || exit /b 1
"%VENV%" -X utf8 build.py "%GAME%" %2 %3
exit /b %errorlevel%
