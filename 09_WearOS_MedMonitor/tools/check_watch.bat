@echo off
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0verify_wear.ps1"
echo.
echo Done. Report: %~dp0wear_report.txt
pause
