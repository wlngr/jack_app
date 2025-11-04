@echo off
setlocal
rem ===== JackApp - Start (OpenAI mode) =====
rem Edit these if needed:
set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
set "PORT=8000"
set "OPENAI_API_KEY=PASTE_YOUR_KEY_HERE"
set "LLM_MODEL=gpt-4o-mini"
set "OPENAI_BASE_URL=https://api.openai.com/v1"

cd /d "%APP_DIR%"
set "AI_ENABLED=true"
set "AI_MODE=openai"

rem Kill any process listening on PORT (optional)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r ":%PORT%.*LISTENING"') do (
  echo [info] Port %PORT% in use by PID %%p - attempting to terminate...
  taskkill /PID %%p /F >nul 2>nul
)

start "JackApp API (OpenAI)" cmd /k "cd /d %APP_DIR% ^&^& set AI_ENABLED=%AI_ENABLED% ^&^& set AI_MODE=%AI_MODE% ^&^& set OPENAI_API_KEY=%OPENAI_API_KEY% ^&^& set LLM_MODEL=%LLM_MODEL% ^&^& set OPENAI_BASE_URL=%OPENAI_BASE_URL% ^&^& uvicorn main:app --port %PORT%"

ping -n 4 127.0.0.1 >nul
start "" http://127.0.0.1:%PORT%/docs
start "" http://127.0.0.1:%PORT%/api/dbinfo
endlocal
