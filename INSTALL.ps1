. "$PSScriptRoot\scripts\Common.ps1"
if ($env:OS -ne 'Windows_NT' -or [Environment]::OSVersion.Version.Build -lt 22000) {
    throw 'Execute a instalação no Windows 11.'
}
if ((Get-Item $PWD.Path).PSDrive.Free -lt 1GB) { throw 'É necessário pelo menos 1 GB livre.' }
if (-not (Test-Path $CaptaPython)) {
    $Python = Get-Command py.exe -ErrorAction SilentlyContinue
    if ($Python) { Invoke-CaptaCommand $Python.Source @('-3.12', '-m', 'venv', '.venv') }
    else {
        Invoke-CaptaCommand 'python.exe' @('-c', 'import sys; assert sys.version_info[:2] == (3,12)')
        Invoke-CaptaCommand 'python.exe' @('-m', 'venv', '.venv')
    }
}
Invoke-CaptaCommand $CaptaPython @('-c', 'import sys; assert sys.version_info[:2] == (3,12)')
$Node = Get-Command node.exe
$NodeVersion = & $Node.Source --version
if ($LASTEXITCODE -ne 0 -or [version]($NodeVersion.TrimStart('v')) -lt [version]'22.12') {
    throw 'Instale Node.js 22.12 ou posterior.'
}
Invoke-CaptaCommand $CaptaPython @('-m', 'pip', 'install', '-r', 'requirements.txt')
Push-Location web
try {
    Invoke-CaptaCommand 'npm.cmd' @('ci')
    Invoke-CaptaCommand 'npm.cmd' @('run', 'build')
} finally { Pop-Location }
Invoke-CaptaCommand $CaptaPython @('-m', 'app.db')
New-Item -ItemType Directory -Path (Join-Path $CaptaData 'inbox') -Force | Out-Null
Write-Host 'Instalação concluída. Execute START.ps1.'
