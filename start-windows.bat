@echo off
cd /d "%~dp0"
python -c "import pypdf" 2>nul || (
  echo Installing pypdf for reading PDF textbooks...
  python -m pip install --quiet pypdf
)
python server.py %*
pause
