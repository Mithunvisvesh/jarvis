@echo off
rem One click for the desktop shortcut: starts Jarvis if needed, then opens the page.
title Starting JARVIS
cd /d "%~dp0"

call :running
if not errorlevel 1 goto open

set JARVIS_ONE_CLICK=1
set JARVIS_WINDOWS=/min
call "%~dp0start_jarvis.bat"
if errorlevel 1 exit /b 1

echo [JARVIS] Waiting until Jarvis answers...
for /l %%i in (1,1,60) do (
    call :running
    if not errorlevel 1 goto open
    ping -n 2 127.0.0.1 >nul
)
echo [JARVIS] [ERROR] Jarvis did not start. Look at the two windows named JARVIS in the taskbar.
pause
exit /b 1

:open
start "" http://localhost:4173
exit /b 0

:running
curl -s -o nul -m 2 http://localhost:8001/api/ai/status || exit /b 1
curl -s -o nul -m 2 http://localhost:4173 || exit /b 1
exit /b 0
