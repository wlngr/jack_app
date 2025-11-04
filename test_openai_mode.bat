@echo off
setlocal
set "PORT=8000"
set "CLIENT_ID=1"

echo == Verificando /api/dbinfo ==
curl -s "http://127.0.0.1:%PORT%/api/dbinfo" && echo. && echo.

echo == Testando /ai/reindex (PowerShell para facilitar JSON) ==
powershell -NoProfile -Command "$b=@{{client_id=%CLIENT_ID%}}|ConvertTo-Json; (Invoke-RestMethod -Method POST -Uri 'http://127.0.0.1:%PORT%/ai/reindex' -ContentType 'application/json' -Body $b) | ConvertTo-Json -Depth 5"

echo.
echo Se a resposta mostrar \"mode\":\"openai\" e \"model\", voce esta conectado ao LLM da OpenAI.
echo.
endlocal
