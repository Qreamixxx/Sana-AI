@echo off
cd /d "%~dp0"
python -c "import pypdf" 2>nul || (
  echo Installing packages for reading PDF textbooks...
  python -m pip install --quiet -r requirements.txt
)
python server.py %*
pause
