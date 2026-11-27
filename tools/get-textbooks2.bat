@echo off
rem Downloads the free official grade 7-9 maths textbooks (Russian editions) listed by the Ministry of Education
rem (gov.kz "Электронные версии учебников") from the publishers' own free-download pages into textbooks\
cd /d "%~dp0.."
if not exist textbooks mkdir textbooks
set LOG=textbooks-download-log2.txt
echo Download started > %LOG%
call :get "Algebra-8-Keleshek-ru.pdf" "http://expert.keleshek-2030.kz/pdfs/alg_8ru.pdf"
call :get "Geometry-8-Keleshek-ru.pdf" "http://expert.keleshek-2030.kz/pdfs/geo_8ru.pdf"
call :get "Algebra-9-Keleshek-ru.pdf" "http://expert.keleshek-2030.kz/pdfs/alg_9ru.pdf"
call :get "Geometry-9-Keleshek-ru.pdf" "http://expert.keleshek-2030.kz/pdfs/geo_9ru.pdf"
call :get "Geometry-7-Atamura-ru.zip" "https://qr.atamura.kz/index.php/s/552eKufMhOYRJNZ/download"
call :get "Algebra-8-Atamura-ru.zip" "https://books.atamura.kz/oc/index.php/s/JfYcIYlfbDeWVM4/download"
call :get "Algebra-9-Atamura-ru.zip" "https://books.atamura.kz/oc/index.php/s/O3cMpNoLsqly3fg/download"
echo DONE >> %LOG%
dir textbooks >> %LOG%
type %LOG%
pause
goto :eof

:get
echo Getting %~1 ...
curl.exe -L --fail -sS --max-time 600 -o "textbooks\%~1" %2 >> %LOG% 2>&1
if errorlevel 1 (echo FAILED %~1 >> %LOG%) else (echo OK %~1 >> %LOG%)
goto :eof
