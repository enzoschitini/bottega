@echo off
rem Adds Bottega to the Start menu of this user, so Windows search finds it.
rem No administrator, no registry. Run it again after moving the folder.
setlocal DisableDelayedExpansion
set "APPDIR=%~dp0"
powershell -NoProfile -Command "$ErrorActionPreference = 'Stop'; $exe = Join-Path $env:APPDIR 'Bottega.exe'; if (-not (Test-Path -LiteralPath $exe)) { Write-Host 'Bottega.exe is not beside this file.'; exit 1 }; $dir = $env:BOTTEGA_SHORTCUT_DIR; if (-not $dir) { $dir = [Environment]::GetFolderPath('Programs') }; $link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $dir 'Bottega.lnk')); $link.TargetPath = $exe; $link.WorkingDirectory = $env:APPDIR; $link.Save(); Write-Host 'Bottega is now in the Start menu.'"
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
