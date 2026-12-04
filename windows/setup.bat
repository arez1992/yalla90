@echo off
rem Yalla 90 - one-time setup on Windows. Run from the yalla90 folder.
cd /d "%~dp0.."
where node >nul 2>nul || (echo Install Node.js 22 LTS from https://nodejs.org first. & pause & exit /b 1)
call npm install || (pause & exit /b 1)
call npx playwright-core install chromium || (pause & exit /b 1)
if not exist .env (copy .env.example .env >nul & echo Created .env - open it in Notepad and fill in the keys.)
rem keep the computer awake while plugged in
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
rem start automatically when you sign in
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
echo @echo off> "%STARTUP%\yalla90.bat"
echo start "Yalla 90" /min cmd /c "\"%CD%\windows\start.bat\"">> "%STARTUP%\yalla90.bat"
echo.
echo Done. Fill in .env, then double-click windows\start.bat
pause
