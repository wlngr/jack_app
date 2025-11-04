@echo off
setlocal
rem ===== JackApp - OLLAMA (LOCAL) =====
set "APP_DIR=C:\Users\stati\Desktop\jack_app\app"
set "PORT=8000"

rem ---- Configura o modo Ollama (sem precisar de .env) ----
set "AI_ENABLED=true"
set "AI_MODE=ollama"
set "LLM_MODEL=llama3.1:8b-instruct"
set "OLLAMA_HOST=http://127.0.0.1:11434"

cd /d "%APP_DIR%"

rem Dependencias minimas
pip show requests >nul 2>nul || pip install requests

rem Checagem rapida do Ollama (deve listar modelos/tags)
echo == Checando Ollama em %OLLAMA_HOST% ==
curl -s "%OLLAMA_HOST%/api/tags" || echo (Se falhar, abra o app do Ollama e rode:  ollama pull llama3.1:8b-instruct)

rem Inicia o servidor numa nova janela com as variaveis acima
start "JackApp API (Ollama)" cmd /k "cd /d %APP_DIR% ^&^& set AI_ENABLED=%AI_ENABLED% ^&^& set AI_MODE=%AI_MODE% ^&^& set LLM_MODEL=%LLM_MODEL% ^&^& set OLLAMA_HOST=%OLLAMA_HOST% ^&^& uvicorn main:app --port %PORT%"

timeout /t 4 >nul
start "" "http://127.0.0.1:%PORT%/docs"
start "" "http://127.0.0.1:%PORT%/api/dbinfo"

echo.
echo [ok] Servidor iniciado. Para confirmar o modo, rode o teste abaixo ou use POST /ai/reindex no Swagger.
echo.
endlocal
