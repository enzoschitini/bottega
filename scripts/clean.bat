@echo off
rem Removes the executables generated inside the project. Saved data is never removed.
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.." || exit /b 1
set "FAILED="

if exist ".cache\package\dist\Bottega\data" (
    echo Move ".cache\package\dist\Bottega\data" elsewhere first. It holds saved data.
    exit /b 1
)

del /q "dist\Bottega-Setup.exe" "dist\Bottega.zip" 2>nul
if exist "dist\Bottega-Setup.exe" set "FAILED=1"
if exist "dist\Bottega.zip" set "FAILED=1"

for /d %%D in ("dist\*") do (
    call :program "%%D\Bottega"
    call :program "%%D"
    rmdir "%%D" 2>nul
)

for %%F in (".cache\package" ".cache\pyinstaller") do (
    if exist %%F rmdir /s /q %%F
    if exist %%F set "FAILED=1"
)

if defined FAILED (
    echo Some files could not be removed. Close Bottega and run this again.
    exit /b 1
)
echo Done. The generated executables were removed.
exit /b 0

rem Removes only what a build writes, then the folder if nothing else is left in it.
:program
if not exist "%~1\Bottega.exe" goto :eof
del /q "%~1\Bottega.exe" 2>nul
if exist "%~1\Bottega.exe" set "FAILED=1" & goto :eof
if exist "%~1\_internal" rmdir /s /q "%~1\_internal"
del /q "%~1\uninstall.exe" "%~1\Create shortcut.bat" "%~1\Remove shortcut.bat" "%~1\LEIA-ME.md" 2>nul
rmdir "%~1" 2>nul
goto :eof
