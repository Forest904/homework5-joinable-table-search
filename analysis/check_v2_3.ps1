param()
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$v23Python = Join-Path $projectRoot '.venv/Scripts/python.exe'
Write-Host 'Regressione offline V1/V2: nessun server, corpus rebuild o reindex.'
& $v23Python -m pytest -m 'not integration' -q --tb=short --junitxml=results/validation/v2-3-offline.xml
if ($LASTEXITCODE -ne 0) { throw 'Regressione fallita: conservare il report e comunicare gli errori.' }
& $v23Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dipendenze incompatibili.' }
Write-Host 'Concluso: results/validation/v2-3-offline.xml.'
