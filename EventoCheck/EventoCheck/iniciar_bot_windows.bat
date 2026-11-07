@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Primeiro execute iniciar_windows.bat para instalar as dependencias.
  pause
  exit /b 1
)
if not exist ".env" (
  echo Arquivo .env nao encontrado. Execute iniciar_windows.bat primeiro.
  pause
  exit /b 1
)
echo.
echo Iniciando o bot do Telegram em modo local...
echo Mantenha este terminal aberto durante os testes.
echo.
".venv\Scripts\python.exe" bot_local.py
if errorlevel 1 (
  echo.
  echo Confira TELEGRAM_BOT_TOKEN e TELEGRAM_BOT_USERNAME no arquivo .env.
)
pause
