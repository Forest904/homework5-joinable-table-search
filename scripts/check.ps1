param()
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$projectPython = Join-Path $projectRoot '.venv/Scripts/python.exe'
$reportDirectory = Join-Path $projectRoot 'results/validation/local'
New-Item -ItemType Directory -Force -Path $reportDirectory | Out-Null
$reportFile = Join-Path $reportDirectory ('offline-' + [guid]::NewGuid().ToString('N') + '.xml')
& $projectPython -m pytest -m 'not integration' -q --tb=short "--junitxml=$reportFile"
if ($LASTEXITCODE -ne 0) { throw 'Test falliti: conservare il report.' }
& $projectPython -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dipendenze incompatibili.' }
Write-Host "Verifiche concluse: $reportFile"
