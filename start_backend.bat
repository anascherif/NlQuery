@echo off
REM Start the NLQuery API locally with hot reload (development only).
REM Run setup_local.py once first to create the database and users.
echo Starting NLQuery backend on http://127.0.0.1:8000 ...
cd /d "%~dp0backend"
set PYTHONPATH=.
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
