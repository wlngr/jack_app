@echo off
setlocal
rem =============================================
rem JackApp - Run in OpenAI mode (LLM online)
rem Usage:
rem   1) Edit the APP_DIR if your path differs.
rem   2) Option A: Pass your key as first arg
rem        run_openai.bat sk-your-openai-key
rem      Option B: Or you'll be prompted to paste it.
rem   3) A janela "JackApp API (OpenAI)" vai abrir com o servidor.
rem   4) O script abre /docs e /api/dbinfo automaticamente.
rem =============================================

set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
set "PORT=8000"
set "AI_ENABLED=true"
set "AI_MODE=openai"
set "LLM_MODEL=gpt-4o-mini"
set "OPENAI_BASE_URL=https://api.openai.com/v1"

rem ----- OpenAI API KEY -----
if "%~1"=="" (
  if "%OPENAI_API_KEY%"=="" (
    echo Digite sua OPENAI_API_KEY (ela NAO fica salva neste arquivo):
    set /p OPENAI_API_KEY=>
  ) else (
    echo Usando OPENAI_API_KEY do ambiente.
  )
) else (
  set "OPENAI_API_KEY=%~1"
)

cd /d "%APP_DIR%"

rem Dependencia usada pelo ai_service.py para chamar a API
python -c "import requests" 1>nul 2>nul
if errorlevel 1 (
  echo [hint] Instalando dependencia 'requests'...
  pip install requests
)

rem Libera a porta (se tiver processo preso)
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r ":%PORT%.*LISTENING"') do (
  echo [info] Port %PORT% in uso por PID %%p - encerrando...
  taskkill /PID %%p /F >nul 2>nul
)

rem Inicia o servidor em nova janela
start "JackApp API (OpenAI)" cmd /k "cd /d %APP_DIR% ^&^& set AI_ENABLED=%AI_ENABLED% ^&^& set AI_MODE=%AI_MODE% ^&^& set OPENAI_API_KEY=%OPENAI_API_KEY% ^&^& set LLM_MODEL=%LLM_MODEL% ^&^& set OPENAI_BASE_URL=%OPENAI_BASE_URL% ^&^& uvicorn main:app --port %PORT%"

rem Abre docs e dbinfo
ping -n 5 127.0.0.1 >nul
start "" http://127.0.0.1:%PORT%/docs
start "" http://127.0.0.1:%PORT%/api/dbinfo

rem Teste rapido: reindex mostra o mode/model no retorno
echo.
echo == Teste rapido: POST /ai/reindex (client_id=1) ==
curl -s -X POST "http://127.0.0.1:%PORT%/ai/reindex" -H "Content-Type: application/json" -d "{\"client_id\":1}"
echo.
echo (Procure por "mode":"openai" e "model":"%LLM_MODEL%")
echo.
endlocal
