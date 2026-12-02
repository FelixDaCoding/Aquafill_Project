@echo off
cd /d "%~dp0aquafill_project"
set PY=%~dp0venv\Scripts\python.exe
if not exist "%PY%" (echo venv not found - run setup_supabase.bat first & pause & exit /b 1)
(
  echo ===== one-time cleanup: move leftover local database files to _to_delete
  if not exist "%~dp0_to_delete" mkdir "%~dp0_to_delete"
  for %%f in (db.sqlite3 test_db.sqlite3 aquafill_project\test_settings.py) do if exist "%%f" (move /y "%%f" "%~dp0_to_delete\" & echo moved %%f)
  echo ===== python / django versions
  "%PY%" -c "import sys, django; print(sys.version); print('Django', django.get_version())"
  echo ===== database in use
  "%PY%" manage.py shell -c "from django.db import connection as c; print(c.vendor, c.settings_dict['HOST'])"
  echo ===== manage.py check
  "%PY%" manage.py check
  echo ===== makemigrations --check
  "%PY%" manage.py makemigrations --check --dry-run
  echo ===== manage.py test - temporary test database on Supabase
  "%PY%" manage.py test home -v 2 --noinput
  echo ===== DONE
) > "%~dp0test_output.txt" 2>&1
