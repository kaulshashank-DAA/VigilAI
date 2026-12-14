@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" scripts\configure_access.py
pause
