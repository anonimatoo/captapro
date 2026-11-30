. "$PSScriptRoot\scripts\Common.ps1"
if (-not (Test-Path $CaptaPython) -or -not (Test-Path 'web\dist\index.html')) { throw 'Execute INSTALL.ps1 primeiro.' }
Test-CaptaStopped
Invoke-CaptaCommand $CaptaPython @('-m', 'app.run', '--open')
