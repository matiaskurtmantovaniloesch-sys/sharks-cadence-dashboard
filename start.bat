@echo off
echo ============================================
echo     Cadence Dashboard - Iniciando...
echo ============================================
cd /d "%~dp0"

if not exist ".venv" (
    echo Criando ambiente virtual...
    py -m venv .venv
)

echo Instalando dependencias...
.venv\Scripts\pip install -r requirements.txt -q

echo.
echo Dashboard disponivel em: http://localhost:8000
echo Pressione Ctrl+C para parar.
echo Abrindo navegador...
echo.

start http://localhost:8000
.venv\Scripts\python app.py
pause
