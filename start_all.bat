@echo off
start "MeMetrics API" cmd /K "cd /d %~dp0backend && ..\.venv\Scripts\activate && uvicorn app:app --host 127.0.0.1 --port 8000 --reload"
start "MeMetrics Frontend" cmd /K "cd /d %~dp0frontend && python -m http.server 5500"
