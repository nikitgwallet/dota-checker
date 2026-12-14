@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
set "SRC=%~dp0"
cd /d "%SRC%"
title Dota Checker - обновление
echo.
echo   ===============================================
echo     Dota Checker (бывший Dota Companion) - обновление
echo   ===============================================
echo.
if not exist "%SRC%patch\dota_companion.py" (
  echo   Рядом нет папки "patch". Распакуй архив целиком и запусти снова.
  pause & exit /b 1
)
for /f "tokens=2 delims==" %%v in ('findstr /b /c:"APP_VERSION =" "%SRC%patch\dota_companion.py"') do set "NEW=%%~v"
set "NEW=!NEW: =!" & set "NEW=!NEW:"=!"

rem --- ищем, куда установлена программа ---
set "T="
for %%D in ("%SRC%" "%SRC%..\" "%LOCALAPPDATA%\Programs\Dota Companion\" "%USERPROFILE%\Desktop\DotaCompanion\" "%USERPROFILE%\Desktop\Dota Companion\" "%USERPROFILE%\Downloads\DotaCompanion\" "%USERPROFILE%\Downloads\Dota Companion\" "%USERPROFILE%\Documents\DotaCompanion\") do (
  if not defined T if exist "%%~D\Dota Companion.exe" set "T=%%~fD"
)
if not defined T (
  echo   Ищу программу на диске C: ^(может занять минуту^)...
  for /f "delims=" %%F in ('dir /s /b "%USERPROFILE%\Dota Companion.exe" 2^>nul') do if not defined T set "T=%%~dpF"
)
if not defined T (
  echo.
  echo   Не нашёл "Dota Companion.exe". Положи этот батник и папку patch
  echo   в папку с программой и запусти снова.
  pause & exit /b 1
)
if not "!T:~-1!"=="\" set "T=!T!\"
set "OLD=очень старая"
if exist "!T!dota_companion.py" for /f "tokens=2 delims==" %%v in ('findstr /b /c:"APP_VERSION =" "!T!dota_companion.py"') do set "OLD=%%~v"
set "OLD=!OLD: =!" & set "OLD=!OLD:"=!"
echo   Папка программы: !T!
echo   Сейчас стоит версия:  !OLD!
echo   Будет установлена:    !NEW!  (в ней все прошлые обновления сразу)
echo.
tasklist /FI "IMAGENAME eq dota2.exe" /NH | find /I "dota2.exe" >nul
if not errorlevel 1 ( echo   Dota 2 запущена - закрой её и нажми любую клавишу. & pause >nul )

echo   [1/4] Закрываю программу...
taskkill /im "Dota Companion.exe" /f >nul 2>&1
timeout /t 2 /nobreak >nul

echo   [2/4] Сохраняю старые файлы в backups\до_обновления...
set "BK=!T!backups\до_обновления_!OLD!"
if not exist "!BK!" mkdir "!BK!" >nul 2>&1
for %%f in (dota_companion.py ui.html overlay.html overlay_lobby.html translator.html quick.html overlay_theme.css ds.css coach.js logo.js skin.js) do if exist "!T!%%f" copy /y "!T!%%f" "!BK!\" >nul

echo   [3/4] Ставлю новые файлы (настройки, профиль и история не трогаются)...
set "BAD=0"
for %%f in ("%SRC%patch\*") do (
  set "NM=%%~nxf"
  set "SKIP="
  if /i "!NM!"=="translator_prompt.txt" if exist "!T!translator_prompt.txt" set "SKIP=1"
  if not defined SKIP copy /y "%%f" "!T!" >nul || set "BAD=1"
)
if "!BAD!"=="1" ( echo   Не все файлы скопировались - запусти батник от имени администратора. & pause & exit /b 1 )

echo   [4/4] Включаю -condebug для Dota (Steam на пару секунд перезапустится)...
del "!T!patch_result.json" >nul 2>&1
start "" /wait "!T!Dota Companion.exe" --fix-condebug
echo.
echo   Готово! Обновлено: !OLD! -^> !NEW!. Запускаю программу.
echo   Если что-то пошло не так - в папке программы есть Откат.bat.
echo.
start "" "!T!Dota Companion.exe"
pause
