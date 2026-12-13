@echo off
chcp 65001 >nul
title Установка Dota Checker
echo.
echo   ==========================================
echo     Dota Checker - установка и обновление
echo   ==========================================
echo.
echo   Сейчас всё скачаю и настрою сам. Python НЕ нужен.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
 "$ErrorActionPreference='Stop'; [Net.ServicePointManager]::SecurityProtocol='Tls12';" ^
 "$dir=Join-Path ([Environment]::GetFolderPath('Desktop')) 'DotaChecker'; $tmp=Join-Path $env:TEMP 'DotaChecker_dl';" ^
 "New-Item -ItemType Directory -Force $tmp | Out-Null;" ^
 "$wv=@('HKLM:\SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}','HKLM:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}','HKCU:\SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}') | Where-Object { Test-Path $_ };" ^
 "if(-not $wv){ Write-Host '  [1/4] Installing Microsoft WebView2...'; $w=Join-Path $tmp 'webview2.exe'; Invoke-WebRequest 'https://go.microsoft.com/fwlink/p/?LinkId=2124703' -OutFile $w -UseBasicParsing; Start-Process $w -ArgumentList '/silent /install' -Wait } else { Write-Host '  [1/4] WebView2 OK' };" ^
 "Write-Host '  [2/4] Downloading latest Dota Checker from GitHub...'; $z=Join-Path $tmp 'DotaChecker.zip';" ^
 "Invoke-WebRequest 'https://github.com/nikitgwallet/dota-checker/releases/latest/download/DotaChecker.zip' -OutFile $z -UseBasicParsing;" ^
 "Get-Process 'Dota Companion' -ErrorAction SilentlyContinue | Stop-Process -Force; Start-Sleep 1;" ^
 "Write-Host ('  [3/4] Unpacking to ' + $dir);" ^
 "$x=Join-Path $tmp 'x'; if(Test-Path $x){Remove-Item $x -Recurse -Force}; Expand-Archive $z $x -Force;" ^
 "New-Item -ItemType Directory -Force $dir | Out-Null; Copy-Item (Join-Path $x 'DotaChecker\*') $dir -Recurse -Force;" ^
 "Write-Host '  [4/4] Desktop shortcut...'; $sh=New-Object -ComObject WScript.Shell; $l=$sh.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Dota Checker.lnk'));" ^
 "$l.TargetPath=Join-Path $dir 'Dota Companion.exe'; $l.WorkingDirectory=$dir; $l.IconLocation=(Join-Path $dir 'checker.ico')+',0'; $l.Description='Dota Checker'; $l.Save();" ^
 "Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue; Start-Process (Join-Path $dir 'Dota Companion.exe') -WorkingDirectory $dir"
if errorlevel 1 (
  echo.
  echo   Не получилось. Проверь интернет ^(или VPN^) и запусти ещё раз.
  echo   Можно скачать вручную: github.com/nikitgwallet/dota-checker/releases/latest
  pause
  exit /b 1
)
echo.
echo   ГОТОВО! Программа запущена, ярлык "Dota Checker" на Рабочем столе.
echo   Дальше: создай профиль - Настройки - вставь свой Steam Web API ключ.
echo   Для обновления просто запусти этот файл ещё раз.
echo.
pause
