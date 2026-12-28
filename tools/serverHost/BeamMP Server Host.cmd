@echo off
rem Starts the BeamMP server so deploys can reload mods without restarting it. Use instead of BeamMP-Server-Watchdog.bat.
cd /d "%~dp0"
where pwsh >nul 2>nul && (pwsh -NoProfile -ExecutionPolicy Bypass -File "%~dp0BeamMP-Server-Host.ps1") || (powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0BeamMP-Server-Host.ps1")
