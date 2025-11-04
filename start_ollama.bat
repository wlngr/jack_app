@echo off
setlocal
rem ===== JackApp - Start (Ollama mode) =====
rem Edit these if needed:
set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
set "PORT=8010"
set "LLM_MODEL=llama3.1:8b-instruct"
set "OLLAMA_HOST=http://127.0.0.1:11434"

cd /d "%APP_DIR%"
set "AI_ENABLED=true"
set "AI_MODE=ollama"

rem Kill any process listening on PORT (optional)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r ":%PORT%.*LISTENING"') do (
  echo [info] Port %PORT% in use by PID %%p - attempting to terminate...
  taskkill /PID %%p /F >nul 2>nul
)

start "JackApp API (Ollama)" cmd /k "cd /d %APP_DIR% ^&^& set AI_ENABLED=%AI_ENABLED% ^&^& set AI_MODE=%AI_MODE% ^&^& set LLM_MODEL=%LLM_MODEL% ^&^& set OLLAMA_HOST=%OLLAMA_HOST% ^&^& uvicorn main:app --port %PORT%"

ping -n 4 127.0.0.1 >nul
start "" http://127.0.0.1:%PORT%/docs
start "" http://127.0.0.1:%PORT%/api/dbinfo
endlocal
