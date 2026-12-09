param()
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$v2Python = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $v2Python)) { throw 'Interprete .venv non trovato.' }
Write-Host 'Regressione offline V1/V2: nessun server, corpus rebuild o reindex.'
& $v2Python -m pytest -m 'not integration' -q --tb=short --junitxml=results/validation/v2-2-offline.xml
if ($LASTEXITCODE -ne 0) { throw 'Regressione fallita: conservare il report e comunicare gli errori.' }
& $v2Python -m pip check
if ($LASTEXITCODE -ne 0) { throw 'Dipendenze incompatibili.' }
Write-Host 'Concluso. Comunicare esito: report results/validation/v2-2-offline.xml.'
