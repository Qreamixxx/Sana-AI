@echo off
cd /d "%~dp0.."
(
 where tesseract
 tesseract --list-langs
 if exist "C:\Program Files\Tesseract-OCR\tesseract.exe" "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs
 python -c "import fitz;print(\"pymupdf ok\")"
 winget --version
) > ocr-check.txt 2>&1
type ocr-check.txt
