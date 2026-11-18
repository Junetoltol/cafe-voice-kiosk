@echo off
rem AVL-01: run from the Windows Startup folder. Starts the server and kiosk windows,
rem and restarts the server if it crashes (AVL-02). See README section 10.
cd /d "%~dp0..\.."
rem Per-PC settings (model path, window positions) go in kiosk.env.bat (copy kiosk.env.example.bat).
if exist "%~dp0kiosk.env.bat" call "%~dp0kiosk.env.bat"
if not exist ".venv\Scripts\pythonw.exe" (
  echo [kiosk] .venv not found. Create the virtual environment first (README section 0).
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m kiosk.launcher %KIOSK_LAUNCH_ARGS% %*
