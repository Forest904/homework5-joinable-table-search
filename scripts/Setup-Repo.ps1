[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Push-Location -LiteralPath (Split-Path $PSScriptRoot -Parent)
try {
    $python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $python)) {
        if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
            throw 'Installa Python 3.12 con il launcher py per Windows e rilancia il setup.'
        }
        & py -3.12 -m venv .venv
        if ($LASTEXITCODE -ne 0) { throw 'Creazione di .venv fallita. Verifica py -3.12 --version.' }
    }
    & $python -c 'import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) else 1)'
    if ($LASTEXITCODE -ne 0) { throw 'La .venv deve usare Python 3.12.' }
    & $python -m pip install --quiet -r requirements.txt
    if ($LASTEXITCODE -ne 0) { throw 'Installazione delle dipendenze fallita.' }
    & $python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Verifica delle dipendenze fallita.' }
    Write-Host 'Ambiente Python pronto.'
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
        Write-Warning 'Installa Docker con Compose per avviare Elasticsearch dalle task.'
    }
}
finally {
    Pop-Location
}
