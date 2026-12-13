# Создаёт ярлык «Dota Checker» на Рабочем столе с иконкой программы
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$desk = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desk 'Dota Checker.lnk'
$exe = Join-Path $dir 'Dota Companion.exe'
$sh = New-Object -ComObject WScript.Shell
$s = $sh.CreateShortcut($lnk)
if (Test-Path $exe) {
  $s.TargetPath = $exe
  $s.Arguments = ''
} else {
  $pyw = (Get-Command pyw.exe -ErrorAction SilentlyContinue).Source
  if (-not $pyw) { $pyw = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source }
  if (-not $pyw) { exit 1 }
  $s.TargetPath = $pyw
  $s.Arguments = '"' + (Join-Path $dir 'dota_companion.py') + '"'
}
$s.WorkingDirectory = $dir
$ico = Join-Path $dir 'checker.ico'; if (-not (Test-Path $ico)) { $ico = Join-Path $dir 'app.ico' }
$s.IconLocation = $ico + ',0'
$s.Description = 'Dota Checker'
$s.Save()
