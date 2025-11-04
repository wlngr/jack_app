@echo off
setlocal
rem ===== JackApp - Quick API tests =====
rem Change if you used a different port:
set "PORT=8000"
set "CLIENT_ID=1"

echo == Health ==
curl -s "http://127.0.0.1:%PORT%/healthz" && echo.

echo == DB Info ==
curl -s "http://127.0.0.1:%PORT%/api/dbinfo" && echo. && echo.

echo == Preview (POST /ai/preview) ==
curl -s -X POST "http://127.0.0.1:%PORT%/ai/preview" -H "Content-Type: application/json" -d "{\"notes_text\":\"Cliente pediu preço e amostra. Reorder provável.\"}" && echo. && echo.

echo == Reindex (POST /ai/reindex) ==
curl -s -X POST "http://127.0.0.1:%PORT%/ai/reindex" -H "Content-Type: application/json" -d "{\"client_id\":%CLIENT_ID%}" && echo. && echo.

echo == Status (GET /ai/status) ==
curl -s "http://127.0.0.1:%PORT%/ai/status?client_id=%CLIENT_ID%" && echo.

endlocal
