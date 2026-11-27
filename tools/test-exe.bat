@echo off
cd /d "%~dp0..\dist\SanaAI"
(
 echo --- worker mode
 SanaAI.exe --extract-worker sample.txt
 echo --- start server on 8765
 start "" /b SanaAI.exe --port 8765 --host 127.0.0.1 --data testdata
 timeout /t 8 /nobreak >nul
 curl.exe -s http://127.0.0.1:8765/api/health
 echo.
 curl.exe -s -o nul -w "index.html HTTP %%{http_code} bytes %%{size_download}\n" http://127.0.0.1:8765/
 curl.exe -s -o nul -w "app.js HTTP %%{http_code} bytes %%{size_download}\n" http://127.0.0.1:8765/app.js
 curl.exe -s -H "X-App: 1" http://127.0.0.1:8765/api/state
 echo.
 taskkill /f /im SanaAI.exe
) > ..\..\exe-test-log.txt 2>&1
type ..\..\exe-test-log.txt
pause
