# Build SanaAI.exe on WINDOWS (PyInstaller cannot cross-compile). Run from the project folder:
#   powershell -ExecutionPolicy Bypass -File tools\build-exe.ps1
# Result: dist\SanaAI\ (copy the whole folder to the school PC; data\ and textbooks\ are created next to the .exe).
$ErrorActionPreference = "Stop"
python -m pip install --quiet pyinstaller -r requirements.txt
python -m PyInstaller --noconfirm --name SanaAI --onedir --console `
  --add-data "static;static" --collect-submodules sana server.py
if (-not (Test-Path dist\SanaAI\textbooks)) { New-Item -ItemType Directory dist\SanaAI\textbooks | Out-Null }
Copy-Item README.md dist\SanaAI\ -ErrorAction SilentlyContinue
Write-Host "Built dist\SanaAI\SanaAI.exe  (double-click, then open http://localhost:8000)"
Write-Host "Test it on a clean PC; if Windows Firewall asks, allow Private networks so phones can connect."
