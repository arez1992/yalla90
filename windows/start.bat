@echo off
rem Yalla 90 - runs the system and restarts it if it stops.
cd /d "%~dp0.."
title Yalla 90
:loop
call npm start
echo Yalla 90 stopped, restarting in 10 seconds...
timeout /t 10 /nobreak >nul
goto loop
