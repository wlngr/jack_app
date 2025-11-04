@echo off
setlocal
set "PORT=8000"
set "CLIENT_ID=1"

echo == /api/dbinfo ==
curl -s "http://127.0.0.1:%PORT%/api/dbinfo" && echo. && echo.

echo == /ai/reindex (PowerShell) ==
powershell -NoProfile -Command "$b = @{ client_id = %CLIENT_ID% } | ConvertTo-Json; (Invoke-RestMethod -Method POST -Uri 'http://127.0.0.1:%PORT%/ai/reindex' -ContentType 'application/json' -Body $b) | ConvertTo-Json -Depth 8"

echo.
echo Procure por \"mode\":\"ollama\" no retorno. Se nao aparecer, confira se o servidor Ollama esta rodando e o modelo foi baixado.
echo.
endlocal
