@echo off
chcp 65001 >nul
setlocal enabledelayedexpansion

cd /d "%~dp0"

echo Starting CamouFlow...

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py
    goto :done
)

py -3.12 main.py
if %ERRORLEVEL% EQU 0 goto :done

python main.py

:done
endlocal