@echo off
rem Runs Bottega from the source code, without building. Its data is in data\ in the project.
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0.."
set "UV_PYTHON_DOWNLOADS=never"
uv run python -m bottega
