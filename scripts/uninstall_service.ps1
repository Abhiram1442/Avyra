# Stops and removes the AVYRA background service.
Stop-ScheduledTask -TaskName "AVYRA" -ErrorAction SilentlyContinue
Unregister-ScheduledTask -TaskName "AVYRA" -Confirm:$false -ErrorAction SilentlyContinue
Write-Host "AVYRA service removed."