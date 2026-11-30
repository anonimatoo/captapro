. "$PSScriptRoot\scripts\Common.ps1"
Invoke-CaptaCommand $CaptaPython @('-m', 'pip', 'check')
Invoke-CaptaCommand $CaptaPython @('-m', 'pip', 'install', '-r', 'requirements-dev.txt')
Invoke-CaptaCommand $CaptaPython @('-m', 'pytest', '-q')
Push-Location web
try { Invoke-CaptaCommand 'npm.cmd' @('run', 'build') } finally { Pop-Location }
if (Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue) {
    $Health = Invoke-RestMethod 'http://127.0.0.1:8765/api/health'
    if ($Health.status -ne 'ok') { throw 'Problema de integridade reportado pelo servidor.' }
    Write-Host 'API saudável.'
}
