@echo off
rem Downloads the free official grade 7-9 maths textbooks (Russian editions) listed by the Ministry of Education
rem (gov.kz "Электронные версии учебников") from the publishers' own free-download pages into textbooks\
cd /d "%~dp0.."
if not exist textbooks mkdir textbooks
set LOG=textbooks-download-log.txt
echo Download started > %LOG%
call :get "Algebra-7-Mektep-ru.epub" "https://mektep.kz/userfiles/010cad6931673eeb18c7378d456c5d4c.epub"
call :get "Geometry-7-Mektep-ru.epub" "https://mektep.kz/userfiles/a7a0bd1ed029c0727ba2a1ea706974c2.epub"
call :get "Algebra-7-Atamura-ru.epub" "https://qr.atamura.kz/index.php/s/GsznNUNt9qiWALn/download"
call :get "Algebra-8-Atamura-ru.epub" "https://books.atamura.kz/oc/index.php/s/JfYcIYlfbDeWVM4/download?path=%%2F&files=Algebra_8kl_2018_RUS%%201_208%%20(%%D0%%BD%%D0%%B5%%20%%D0%%B4%%D0%%BB%%D1%%8F%%20%%D0%%BF%%D0%%B5%%D1%%87%%D0%%B0%%D1%%82%%D0%%B8).epub"
call :get "Geometry-8-Mektep-ru.epub" "https://mektep.kz/userfiles/cd6f3ec599d2ffb3c0c63ea300ddd9f8.epub"
call :get "Algebra-9-Mektep-part1-ru.epub" "https://mektep.kz/userfiles/8b05279de540512f9e753fcb0460679f.epub"
call :get "Algebra-9-Mektep-part2-ru.epub" "https://mektep.kz/userfiles/58ee07dbda48bd8434c51e569767eac5.epub"
call :get "Algebra-9-Atamura-ru.epub" "https://books.atamura.kz/oc/index.php/s/O3cMpNoLsqly3fg/download?path=%%2F&files=4334_Algebra_9_klass_ryss.epub"
call :get "Geometry-9-Mektep-ru.epub" "https://mektep.kz/userfiles/2f0494c29ed6285c1e3f133351554f4b.epub"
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
