@echo off
chcp 65001 >nul
echo Устанавливаю библиотеки для саундпада...
py -m pip install --upgrade sounddevice soundfile numpy pywebview
echo.
echo Готово. Запускай run.bat
pause
