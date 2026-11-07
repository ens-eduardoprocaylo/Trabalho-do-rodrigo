@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Criando ambiente virtual...
  py -m venv .venv
  if errorlevel 1 goto :fail
)
echo Instalando/verificando dependencias...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :fail
if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo.
  echo IMPORTANTE: Edite o arquivo .env e defina ADMIN_PASSWORD e SECRET_KEY.
  notepad ".env"
)
echo.
echo Acesse http://127.0.0.1:5000 no navegador
".venv\Scripts\python.exe" app.py
pause
exit /b 0
:fail
echo Falha na instalacao. Confira o Python e sua conexao com a internet.
pause
exit /b 1
