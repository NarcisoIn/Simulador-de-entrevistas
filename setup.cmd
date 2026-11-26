@echo off
rem Equivalente de make setup en Windows. Doble clic o ejecutar desde la carpeta del repo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup.ps1"
pause
