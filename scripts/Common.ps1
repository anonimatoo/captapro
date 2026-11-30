$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
Set-Location (Split-Path -Parent $PSScriptRoot)
$CaptaPython = Join-Path $PWD '.venv\Scripts\python.exe'
if (-not $env:CAPTA_DATA) { $env:CAPTA_DATA = Join-Path $PWD 'data' }
$CaptaData = $env:CAPTA_DATA
function Invoke-CaptaCommand {
    param([string]$Executable, [string[]]$Arguments)
    & $Executable @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Falha em $Executable (código $LASTEXITCODE)." }
}
function Test-CaptaStopped {
    $Connection = Get-NetTCPConnection -LocalPort 8765 -State Listen -ErrorAction SilentlyContinue
    if ($Connection) { throw 'A porta 8765 está em uso. Encerre o aplicativo antes desta operação.' }
}
