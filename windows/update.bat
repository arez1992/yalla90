@echo off
rem Yalla 90 - get the latest version. Close the Yalla 90 window first.
cd /d "%~dp0.."
git pull && call npm install
pause
