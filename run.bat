@echo off
cd /d "%~dp0"
if exist "Dota Companion.exe" (
  if not exist "%USERPROFILE%\Desktop\Dota Checker.lnk" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0make_shortcut.ps1"
  start "" "Dota Companion.exe"
  exit /b
)
if not exist "%USERPROFILE%\Desktop\Dota Checker.lnk" powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0make_shortcut.ps1"
start "" pyw "%~dp0dota_companion.py"
