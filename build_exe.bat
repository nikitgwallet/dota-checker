@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Сборка Dota Companion.exe
echo.
echo   Собираю Dota Companion.exe — это займёт 1-3 минуты.
echo   Подробности пишутся в build.log
echo.
set "PY=py -3.14"
%PY% -c "import sys" >nul 2>&1 || set "PY=py"
echo [1/3] Ставлю нужные библиотеки...
%PY% -m pip install --upgrade pyinstaller pywebview sounddevice soundfile numpy > build.log 2>&1
if errorlevel 1 goto fail
echo [2/3] Собираю программу...
%PY% -m PyInstaller --noconfirm --clean --onefile --windowed --name "Dota Companion" --icon app.ico ^
  --add-data "ui.html;." --add-data "icon.png;." --add-data "icon.svg;." --add-data "app.ico;." ^
  --collect-all webview --hidden-import dota_companion --paths . launcher.py >> build.log 2>&1
if errorlevel 1 goto fail
copy /y "dist\Dota Companion.exe" "Dota Companion.exe" >nul
echo [3/3] Обновляю ярлык на Рабочем столе...
del "%USERPROFILE%\Desktop\Dota Companion.lnk" >nul 2>&1
powershell -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "%~dp0make_shortcut.ps1"
rmdir /s /q build >nul 2>&1
echo.
echo   ГОТОВО!  Запускай «Dota Companion» с Рабочего стола.
echo.
pause
exit /b 0
:fail
echo.
echo   Не получилось собрать. Напиши Claude — он посмотрит build.log.
echo.
pause
exit /b 1
