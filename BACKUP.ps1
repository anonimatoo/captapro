param([string]$Destination)
. "$PSScriptRoot\scripts\Common.ps1"
if (-not $Destination) { $Destination = Join-Path $CaptaData "backups\capta-$(Get-Date -Format 'yyyyMMdd-HHmmss').sqlite3" }
Invoke-CaptaCommand $CaptaPython @('-m', 'app.backup', 'backup', $Destination)
