# Run on the school server (Windows) from the offline bundle folder:  powershell -ExecutionPolicy Bypass -File INSTALL.ps1
# Needs python-*.exe and OllamaSetup.exe in this folder (put there when the bundle was made).
$ErrorActionPreference = "Stop"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$dest = "C:\Sana"
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
  $py = Get-ChildItem $here -Filter "python-*.exe" | Select-Object -First 1
  if ($py) { Start-Process $py.FullName -ArgumentList "/quiet InstallAllUsers=1 PrependPath=1" -Wait } else { Write-Host "Install Python 3.11+ first"; exit 1 }
}
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
  $ol = Join-Path $here "OllamaSetup.exe"
  if (Test-Path $ol) { Start-Process $ol -ArgumentList "/VERYSILENT" -Wait }
}
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item "$here\app\*" $dest -Recurse -Force
python -m pip install --no-index --find-links "$here\wheels" -r "$dest\requirements.txt"
$m = Join-Path $here "models\ollama-models"
if (Test-Path $m) { Copy-Item "$m\*" "$env:USERPROFILE\.ollama\models" -Recurse -Force }
& "$dest\tools\install-autostart.ps1"
Write-Host "Done. Open http://localhost:8000 and set the admin password."
