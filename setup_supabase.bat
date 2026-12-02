@echo off
cd /d "%~dp0"
call :main > "%~dp0supabase_output.txt" 2>&1
exit /b

:main
set PYEXE=%LOCALAPPDATA%\Programs\Python\Python312\python.exe
set VPY=%~dp0venv\Scripts\python.exe

echo ===== 0. .env
if exist "%~dp0aquafill_project\.env" (echo .env already present) else (copy "%~dp0..\aquafill_project\.env" "%~dp0aquafill_project\.env")
if not exist "%~dp0aquafill_project\.env" (echo ERROR: no .env found & echo ===== DONE & goto :eof)

echo ===== 1. Python 3.12
if exist "%PYEXE%" goto :havepy
echo downloading python-3.12.10-amd64.exe from python.org ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-WebRequest -UseBasicParsing https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe -OutFile $env:TEMP\python-3.12.10-amd64.exe"
echo installing (per-user, quiet) ...
"%TEMP%\python-3.12.10-amd64.exe" /quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0
:havepy
if not exist "%PYEXE%" (echo ERROR: Python 3.12 not found at %PYEXE% & echo ===== DONE & goto :eof)
"%PYEXE%" --version

echo ===== 2. venv + packages
if not exist "%VPY%" "%PYEXE%" -m venv "%~dp0venv"
"%VPY%" -m pip install --disable-pip-version-check -q -r "%~dp0aquafill_project\requirements.txt"
"%VPY%" -c "import django, psycopg2; print('Django', django.get_version(), '/ psycopg2', psycopg2.__version__)"
if errorlevel 1 (echo ERROR: packages missing & echo ===== DONE & goto :eof)

echo ===== 3. back up old Supabase tables
"%VPY%" "%~dp0backup_old_tables.py"
if errorlevel 1 (echo ERROR: backup step failed, stopped before creating tables & echo ===== DONE & goto :eof)

echo ===== 4. create new tables
cd /d "%~dp0aquafill_project"
"%VPY%" manage.py migrate
if errorlevel 1 (echo ERROR: migrate failed & echo ===== DONE & goto :eof)

echo ===== 5. sample data
"%VPY%" manage.py seed_aquafill

echo ===== 6. connection check
"%VPY%" manage.py check_supabase
echo ===== DONE
goto :eof
