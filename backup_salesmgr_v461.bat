@echo off
setlocal
REM === Sales Manager 2.0 - Backup Script (v4.6.1) ===
REM Place this file inside the 'jack_app' folder (same level as 'app' and 'backups').
REM It will create a timestamped ZIP inside the 'backups' folder with everything from 'app'.

REM Resolve base folder (folder where this .bat is located)
set "BASE=%~dp0"
REM Remove trailing backslash if present
IF "%BASE:~-1%"=="\" set "BASE=%BASE:~0,-1%"

set "APP_DIR=%BASE%\app"
set "BACKUP_DIR=%BASE%\backups"

echo.
echo [Backup] Base:        %BASE%
echo [Backup] App dir:     %APP_DIR%
echo [Backup] Backup dir:  %BACKUP_DIR%
echo.

REM Create backups dir if missing and zip everything under app into a timestamped file
powershell -NoLogo -NoProfile -Command ^
  "$ErrorActionPreference='Stop';" ^
  "$base = '%BASE%';" ^
  "$app  = '%APP_DIR%';" ^
  "$out  = '%BACKUP_DIR%';" ^
  "New-Item -ItemType Directory -Force $out | Out-Null;" ^
  "$stamp = Get-Date -Format 'yyyyMMdd_HHmm';" ^
  "$zip = Join-Path $out ('salesmgr_v4.6.1_' + $stamp + '.zip');" ^
  "Compress-Archive -Path (Join-Path $app '*') -DestinationPath $zip -Force;" ^
  "Write-Host ('[Backup] ZIP created: ' + $zip)"

echo.
echo [Backup] Done. Press any key to close.
pause >nul
endlocal
