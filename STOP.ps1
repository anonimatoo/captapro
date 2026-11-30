. "$PSScriptRoot\scripts\Common.ps1"
$State = Join-Path $CaptaData 'process.json'
if (-not (Test-Path $State)) { Write-Host 'Nenhum processo registrado.'; return }
$ProcessState = Get-Content -Raw $State | ConvertFrom-Json
if ($ProcessState.token -notmatch '^[a-f0-9]{40}$') { throw 'Estado de processo inválido.' }
Set-Content -Path (Join-Path $CaptaData 'stop') -Value $ProcessState.token -Encoding ascii
for ($Index = 0; $Index -lt 20; $Index++) {
    if (-not (Test-Path $State)) { Write-Host 'Servidor encerrado.'; return }
    Start-Sleep -Seconds 1
}
throw 'O servidor ainda não confirmou o encerramento. Verifique sua janela.'
