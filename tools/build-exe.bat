@echo off
cd /d "%~dp0.."
(
 echo --- where python
 where python
 where py
 python --version
 echo --- build
 powershell -NoProfile -ExecutionPolicy Bypass -File tools\build-exe.ps1
 echo EXIT CODE %ERRORLEVEL%
) > build-log.txt 2>&1
type build-log.txt
pause
