param([Parameter(Mandatory=$true)][string]$File)
$BackupFile = (Resolve-Path -LiteralPath $File).Path
. "$PSScriptRoot\scripts\Common.ps1"
Test-CaptaStopped
if ((Read-Host 'Digite RESTAURAR para substituir a base operacional') -cne 'RESTAURAR') { return }
if (Test-Path (Join-Path $CaptaData 'capta.sqlite3')) { & "$PSScriptRoot\BACKUP.ps1" }
Invoke-CaptaCommand $CaptaPython @('-m', 'app.backup', 'restore', $BackupFile)
