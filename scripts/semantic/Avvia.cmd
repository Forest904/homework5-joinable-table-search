@echo off
setlocal
if not exist "%~dp0server.json" (
    copy "%~dp0server.example.json" "%~dp0server.json" >nul
    echo Compila "%~dp0server.json", poi esegui di nuovo Avvia.cmd.
    pause
    exit /b 2
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Genera-Descrizioni.ps1" -Config "%~dp0server.json" %*
set "result=%ERRORLEVEL%"
exit /b %result%
