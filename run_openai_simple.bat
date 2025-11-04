@echo off
setlocal
rem ===== JackApp - OpenAI (SIMPLIFICADO) =====
set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
set "PORT=8000"

rem --- Configure AI ---
set "AI_ENABLED=true"
set "AI_MODE=openai"
set "LLM_MODEL=gpt-4o-mini"
set "OPENAI_BASE_URL=https://api.openai.com/v1"

rem --- Ask/OpenAI key (arg 1 or prompt) ---
if "%~1"=="" (
  if "%OPENAI_API_KEY%"=="" (
    set /p OPENAI_API_KEY=Digite sua OPENAI_API_KEY: 
  ) else (
    echo [info] Usando OPENAI_API_KEY do ambiente.
  )
) else (
  set "OPENAI_API_KEY=%~1"
)

cd /d "%APP_DIR%"

rem --- Ensure 'requests' exists ---
python -c "import requests" 1>nul 2>nul
if errorlevel 1 (
  echo [hint] Instalando dependencia 'requests'...
  pip install requests
)

rem --- Start server (no netstat/for) ---
start "JackApp API (OpenAI)" cmd /k "cd /d %APP_DIR% ^&^& set AI_ENABLED=%AI_ENABLED% ^&^& set AI_MODE=%AI_MODE% ^&^& set OPENAI_API_KEY=%OPENAI_API_KEY% ^&^& set LLM_MODEL=%LLM_MODEL% ^&^& set OPENAI_BASE_URL=%OPENAI_BASE_URL% ^&^& uvicorn main:app --port %PORT%"

timeout /t 4 >nul
start "" "http://127.0.0.1:%PORT%/docs"
start "" "http://127.0.0.1:%PORT%/api/dbinfo"

echo.
echo [ok] Servidor iniciado. Deixe a janela "JackApp API (OpenAI)" aberta.
echo Abra /docs e use POST /ai/reindex para verificar "mode":"openai".
echo.
endlocal
