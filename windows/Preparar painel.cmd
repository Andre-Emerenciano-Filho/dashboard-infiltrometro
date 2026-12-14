@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto instalar
py -3.12 -m venv .venv
if errorlevel 1 goto falhou
:instalar
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto falhou
echo Pronto. Abra "Abrir painel em rede.cmd" ou "Abrir painel.cmd".
pause
exit /b 0
:falhou
echo Confira a instalacao do Python 3.12 com o inicializador py e a conexao com a internet.
pause
exit /b 1
