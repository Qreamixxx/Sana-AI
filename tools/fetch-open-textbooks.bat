@echo off
cd /d "%~dp0.."
python tools\fetch_open_textbooks.py > fetch-open-log.txt 2>&1
type fetch-open-log.txt
pause
