@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv
  if errorlevel 1 goto failed
  .venv\Scripts\python.exe -m pip install -r requirements.txt
  if errorlevel 1 goto failed
)
.venv\Scripts\python.exe share.py start
if errorlevel 1 goto failed
exit /b 0
:failed
echo Sharing failed. Copy the last error lines when asking for help.
pause
exit /b 1
