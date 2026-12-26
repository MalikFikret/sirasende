@echo off
rem Local start on Windows: Docker Desktop must be running.
cd /d "%~dp0"

if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || python -m venv .venv || goto error
)
.venv\Scripts\python -m pip install --quiet --disable-pip-version-check -r requirements.txt || goto error
.venv\Scripts\python scripts\create_env.py || goto error
docker compose up -d --wait || goto error
.venv\Scripts\python manage.py migrate --no-input || goto error
.venv\Scripts\python manage.py createcachetable || goto error
.venv\Scripts\python manage.py ensure_admin || goto error
.venv\Scripts\python manage.py seed_demo --if-empty || goto error

echo.
echo SiraSende: http://127.0.0.1:8000   (stop: Ctrl+C)
echo Demo account: kervan.yonetici - the password is DEMO_PASSWORD in the .env file
echo.
.venv\Scripts\python manage.py runserver 127.0.0.1:8000
exit /b

:error
echo.
echo START FAILED - read the message above. Is Docker Desktop running?
pause
exit /b 1
