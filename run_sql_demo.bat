@echo off
cd /d "%~dp0aquafill_project"
"%~dp0venv\Scripts\python.exe" "%~dp0sql_demo.py" > "%~dp0sql_output.txt" 2>&1
