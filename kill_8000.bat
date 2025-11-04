@echo off
for /f "tokens=5" %%p in ('netstat -ano ^| findstr /r ":8000.*LISTENING"') do (
  echo Matando PID %%p na porta 8000...
  taskkill /PID %%p /F >nul 2>nul
)
echo Pronto.
