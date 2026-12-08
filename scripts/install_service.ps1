# Registers AVYRA to start at sign-in, with no window, and restart if it stops.
# Paths are derived from this script's location, so it works from any folder.
$root = Split-Path -Parent $PSScriptRoot
$pyw = Join-Path $root ".venv\Scripts\pythonw.exe"
if (-not (Test-Path $pyw)) {
    throw "Cannot find $pyw. Create the virtual environment in this project first."
}

$action = New-ScheduledTaskAction -Execute $pyw -Argument "-m backend.service" -WorkingDirectory $root
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) `
    -ExecutionTimeLimit (New-TimeSpan -Seconds 0)

Register-ScheduledTask -TaskName "AVYRA" -Action $action -Trigger $trigger -Settings $settings `
    -Description "Runs the AVYRA local approval service at sign-in." -Force | Out-Null
Start-ScheduledTask -TaskName "AVYRA"
Write-Host "AVYRA service installed and started."