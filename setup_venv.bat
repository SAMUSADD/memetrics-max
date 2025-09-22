@echo off
cd /d %~dp0
py -m venv .venv
call .venv\Scripts\activate
pip install --upgrade pip
pip install -r backend\requirements.txt
echo Ready. Run start_all.bat
