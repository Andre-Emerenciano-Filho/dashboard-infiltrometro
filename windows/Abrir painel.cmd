@echo off
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
    echo Execute "windows\Preparar painel.cmd" antes de abrir o painel.
    pause
    exit /b 1
)
".venv\Scripts\python.exe" iniciar_painel.py %*
if errorlevel 1 pause
