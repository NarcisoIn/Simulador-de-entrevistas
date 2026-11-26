@echo off
rem Equivalente de make dev en Windows: abre http://localhost:4321. Ctrl+C para detener.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\dev.ps1"
pause
