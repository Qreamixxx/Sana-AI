# Registers Sana AI to start automatically when you sign in to Windows.
# Run once, in PowerShell:   powershell -ExecutionPolicy Bypass -File tools\install-autostart.ps1
# Remove with:               Unregister-ScheduledTask -TaskName "Sana AI" -Confirm:$false
$root = Split-Path -Parent $PSScriptRoot
$py = (Get-Command python -ErrorAction Stop).Source
$action = New-ScheduledTaskAction -Execute $py -Argument "server.py" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)
Register-ScheduledTask -TaskName "Sana AI" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Sana AI will start when you sign in. Logs: $root\data\logs\server.log"
Write-Host "Tip: also allow Python through Windows Firewall on Private networks so phones can connect."
