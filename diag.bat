@echo off
chcp 65001 >nul
py "%~dp0dota_companion.py" --diag
pause
