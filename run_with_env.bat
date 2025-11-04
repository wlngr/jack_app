@echo off
setlocal
rem ===== JackApp - Rodar lendo .env (python-dotenv) =====
set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
cd /d "%APP_DIR%"

rem Garante dependencias minimas
pip show python-dotenv >nul 2>nul || pip install python-dotenv
pip show requests >nul 2>nul || pip install requests

rem Sobe o servidor (sem precisar setar variaveis no CMD)
start "JackApp API (.env)" cmd /k "cd /d %APP_DIR% ^&^& uvicorn main:app"

timeout /t 3 >nul
start "" "http://127.0.0.1:8000/docs"
start "" "http://127.0.0.1:8000/api/dbinfo"
endlocal
