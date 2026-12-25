@echo off
cd /d "%~dp0"
if not exist .venv py -3.12 -m venv .venv
call .venv\Scripts\activate.bat || (pause & exit /b 1)
pip install -r requirements.txt -r requirements-ai.txt || (pause & exit /b 1)
python main.py
pause
