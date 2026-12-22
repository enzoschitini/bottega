@echo off
rem Builds Bottega and writes Bottega.zip in the folder you choose.
rem   scripts\make-zip.bat                     asks for the folder
rem   scripts\make-zip.bat "D:\Apps\output"    uses that folder
rem The build itself stays in .cache\package inside the project.
setlocal EnableExtensions DisableDelayedExpansion

set "OUT=%~1"
if not defined OUT set /p "OUT=Full path of the folder for Bottega.zip: "
if not defined OUT goto badpath
set "OUT=%OUT:"=%"
if "%OUT:~1,2%"==":\" goto goodpath
if "%OUT:~0,2%"=="\\" goto goodpath
:badpath
echo Give the full path of a folder, for example D:\Apps\output
goto fail

:goodpath
where uv >nul 2>nul
if errorlevel 1 echo uv was not found. It is needed to build. & goto fail
if not exist "%OUT%\" mkdir "%OUT%"
if not exist "%OUT%\" echo The folder could not be created. & goto fail

pushd "%~dp0.."
set "UV_CACHE_DIR=%CD%\.cache\uv"
set "UV_PYTHON_DOWNLOADS=never"
set "PYINSTALLER_CONFIG_DIR=%CD%\.cache\pyinstaller"
set "STAGE=%CD%\.cache\package"
rem a build would erase data saved by a copy run from the staging folder
if exist "%STAGE%\dist\Bottega\data" echo Move "%STAGE%\dist\Bottega\data" elsewhere first. & goto failpop

uv run pyinstaller bottega.spec --noconfirm --distpath "%STAGE%\dist" --workpath "%STAGE%\build"
if errorlevel 1 echo The build failed. & goto failpop
copy /y "scripts\package\*.bat" "%STAGE%\dist\Bottega\" >nul
if errorlevel 1 goto failpop
"%SystemRoot%\System32\tar.exe" -a -c -f "%OUT%\Bottega.zip" -C "%STAGE%\dist" Bottega
if errorlevel 1 echo The zip could not be written. & goto failpop
popd

echo.
echo Done: %OUT%\Bottega.zip
if "%~1"=="" pause
exit /b 0

:failpop
popd
:fail
if "%~1"=="" pause
exit /b 1
