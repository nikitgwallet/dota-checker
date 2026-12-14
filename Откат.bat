@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"
title Dota Companion — откат версии
echo.
echo   Dota Companion — вернуть прошлую версию
echo   ---------------------------------------
if not exist "backups" (
  echo   Сохранённых версий пока нет.
  pause
  exit /b
)
set n=0
for /f "delims=" %%d in ('dir /b /ad /o-n "backups"') do (
  if exist "backups\%%d\dota_companion.py" (
    set /a n+=1
    set "v!n!=%%d"
    echo   !n!. %%d
  )
)
if %n%==0 (
  echo   Сохранённых версий пока нет.
  pause
  exit /b
)
echo.
echo   1 — самая свежая. Сначала закрой программу (и в трее тоже).
set /p k=  Номер версии (Enter — отмена): 
if "%k%"=="" exit /b
set "d=!v%k%!"
if not defined d (
  echo   Нет такой версии.
  pause
  exit /b
)
for %%f in (dota_companion.py ui.html overlay.html overlay_lobby.html translator.html quick.html overlay_theme.css ds.css coach.js logo.js skin.js translator_prompt_default.txt) do (
  if exist "backups\!d!\%%f" copy /y "backups\!d!\%%f" "%%f" >nul
)
echo.
echo   Готово: вернул версию !d!. Запусти программу заново.
pause
