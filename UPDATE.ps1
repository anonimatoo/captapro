. "$PSScriptRoot\scripts\Common.ps1"
Test-CaptaStopped
$Changes = & git status --porcelain
if ($LASTEXITCODE -ne 0 -or $Changes) { throw 'Resolva alterações no checkout antes de atualizar.' }
if (Test-Path (Join-Path $CaptaData 'capta.sqlite3')) { & "$PSScriptRoot\BACKUP.ps1" }
Invoke-CaptaCommand 'git' @('pull', '--ff-only')
& "$PSScriptRoot\INSTALL.ps1"
