@echo off
rem Removes the Start menu shortcut. The application folder is not touched.
setlocal DisableDelayedExpansion
powershell -NoProfile -Command "$dir = $env:BOTTEGA_SHORTCUT_DIR; if (-not $dir) { $dir = [Environment]::GetFolderPath('Programs') }; $link = Join-Path $dir 'Bottega.lnk'; if (Test-Path -LiteralPath $link) { Remove-Item -LiteralPath $link; Write-Host 'Shortcut removed.' } else { Write-Host 'There was no shortcut.' }"
set "RESULT=%ERRORLEVEL%"
pause
exit /b %RESULT%
