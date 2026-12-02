@echo off
cd /d "%~dp0aquafill_project"
set PY=%~dp0venv\Scripts\python.exe
if not exist "%PY%" (echo venv not found - run setup_supabase.bat first & pause & exit /b 1)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr ":8000 " ^| findstr LISTENING') do taskkill /PID %%p /F >nul 2>&1
"%PY%" manage.py migrate
echo.
echo  AquaFill (Supabase) is running at http://127.0.0.1:8000/   (login: admin / admin12345)
echo  Press Ctrl+C to stop.
echo.
"%PY%" manage.py runserver 127.0.0.1:8000
pause
