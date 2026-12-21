@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto install
python3.12 -m venv .venv || py -3.12 -m venv .venv || python -m venv .venv || goto failed
:install
if exist ".venv\lens-scan-ready" goto run
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
echo installed > ".venv\lens-scan-ready"
:run
echo Starting Major Project. Leave this window open while reading.
".venv\Scripts\python.exe" app.py || goto failed
exit /b
:failed
echo Setup or startup failed. Check the output above and use 64-bit Python 3.12.
pause
