@echo off
echo Starting NLQuery Backend...
cd backend
set PYTHONPATH=.
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
