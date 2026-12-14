@echo off
setlocal
cd /d "%~dp0"

where py >nul 2>&1
if not errorlevel 1 (
    start "" py "%~dp0npc_ui.py"
    exit /b 0
)

where python >nul 2>&1
if not errorlevel 1 (
    start "" python "%~dp0npc_ui.py"
    exit /b 0
)

echo Python was not found.
echo Install Python 3 and enable the "Add Python to PATH" option, then run this file again.
pause
exit /b 1
