@echo off
setlocal
set "PYTHONPATH="
set "PYTHONHOME="
set "VENV=%~dp0.venv\Scripts\python.exe"
if exist "%VENV%" goto ready
py -3.12 -m venv "%~dp0.venv"
if errorlevel 1 python -m venv "%~dp0.venv"
if errorlevel 1 exit /b 1
:ready
"%VENV%" -c "import sys;sys.exit(0 if sys.version_info[:2]==(3,12) and sys.maxsize>2**32 else 'Install CPython 3.12 x64 and recreate .venv.')" || exit /b 1
"%VENV%" -X utf8 "%~dp0build.py" %* --check || exit /b 1
for %%a in (%*) do if /i "%%~a"=="--check" exit /b 0
if /i "%~1"=="--help" exit /b 0
if /i "%~1"=="-h" exit /b 0
for %%a in (%*) do if /i "%%~a"=="--package-only" goto run
for %%a in (%*) do if /i "%%~a"=="--engine" goto engine
for %%a in (%*) do if /i "%%~a"=="--subtitles" goto subtitles
"%VENV%" -m pip install -r "%~dp0requirements.txt" || exit /b 1
goto run
:subtitles
"%VENV%" -m pip install -c "%~dp0requirements.txt" pefile pykakasi SudachiPy SudachiDict-core || exit /b 1
goto run
:engine
"%VENV%" -m pip install -c "%~dp0requirements.txt" Pillow ziglang || exit /b 1
:run
"%VENV%" -X utf8 "%~dp0build.py" %*
exit /b %errorlevel%
