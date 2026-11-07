@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" diagnosticar_bot.py
) else (
  py diagnosticar_bot.py
)
echo.
pause
