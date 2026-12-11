[CmdletBinding()]
param(
    [string]$Generation,
    [ValidateSet('fixture', 'sample', 'full')][string]$Scope = 'fixture',
    [string]$Source,
    [string]$RawSha256,
    [string]$Archive,
    [string]$ArchiveSha256,
    [string]$Selection,
    [long]$ReserveBytes = 0,
    [int]$ElasticPort = 9200,
    [int]$ApiPort = 8511,
    [int]$ExplorerPort = 8503,
    [switch]$UseRunningElastic,
    [switch]$Audit
)
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent)
$python = Join-Path (Get-Location) '.venv\Scripts\python.exe'
$root = 'data/processed/lexical'
$phase = 'prerequisiti'
$env:ELASTIC_PORT = "$ElasticPort"
$env:MENTOR_ELASTIC_URL = "http://127.0.0.1:$ElasticPort"
$env:MENTOR_EXPLORER_API = "http://127.0.0.1:$ApiPort"
$env:MENTOR_LEXICAL_ROOT = $root

function Invoke-Checked {
    param([string]$Program, [string[]]$Arguments)
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program terminato con codice $LASTEXITCODE" }
}

function Wait-Endpoint {
    param([string]$Uri, [System.Diagnostics.Process]$Process)
    for ($i = 0; $i -lt 60; $i++) {
        if ($Process -and $Process.HasExited) { throw "Processo terminato prima di rispondere a $Uri" }
        try { return (Invoke-RestMethod -Uri $Uri -TimeoutSec 2) }
        catch { Start-Sleep -Seconds 1 }
    }
    throw "Nessuna risposta da $Uri"
}

try {
    if (-not (Test-Path -LiteralPath $python)) {
        Invoke-Checked py @('-3.12', '-m', 'venv', '.venv')
        Invoke-Checked $python @('-m', 'pip', 'install', '-r', 'requirements.txt')
    }
    Invoke-Checked $python @('-c', "import sys, duckdb, pyarrow, elasticsearch, starlette, uvicorn, streamlit; assert sys.version_info[:2] == (3, 12)")
    $phase = 'avvio Elasticsearch'
    try {
        if (-not $UseRunningElastic) { Invoke-Checked docker @('compose', 'up', '-d', 'elasticsearch') }
        if ($Generation) { $null = Wait-Endpoint "$env:MENTOR_ELASTIC_URL/_cluster/health" }
    }
    catch {
        if ($Generation) { throw }
        Write-Warning 'Elasticsearch indisponibile. Explorer puo aprire il catalogo attivo.'
    }
    $base = @('-m', 'src.lexical', '--root', $root, '--url', $env:MENTOR_ELASTIC_URL)

    if ($Generation) {
        if (-not $Source) {
            if ($Scope -eq 'fixture') { $Source = 'data/synthetic/v2_tables.jsonl' }
            elseif ($Scope -eq 'full') { $Source = 'data/raw/tables.json' }
            else { throw 'Per il campione indicare -Source e -Selection.' }
        }
        if ($Scope -eq 'full' -and (-not $RawSha256 -or $ReserveBytes -le 0)) {
            throw 'Per il full indicare SHA-256 e spazio su disco concordato.'
        }
        if ($Archive -and -not (Test-Path -LiteralPath (Join-Path $root "$Generation/manifest.json"))) {
            if (-not $ArchiveSha256 -or -not $RawSha256) { throw 'Indicare entrambi gli SHA-256.' }
            $phase = 'verifica ed estrazione archivio'
            Invoke-Checked $python ($base + @('extract', $Archive, $Source, '--archive-sha256', $ArchiveSha256,
                                               '--sha256', $RawSha256, '--reserve-bytes', "$ReserveBytes"))
        }
        $phase = 'Elaborazione raw e verifica Parquet'
        $arguments = $base + @('build', $Generation, $Source, '--scope', $Scope, '--reserve-bytes', "$ReserveBytes")
        if ($RawSha256) { $arguments += @('--sha256', $RawSha256) }
        if ($Selection) { $arguments += @('--selection', $Selection) }
        if ($Audit) { $arguments += '--audit' }
        Invoke-Checked $python $arguments
        $phase = 'Indicizzazione e verifica Elasticsearch'
        Invoke-Checked $python ($base + @('index', $Generation))
        $phase = 'Attivazione generazione'
        Invoke-Checked $python ($base + @('activate', $Generation))
    }

    $phase = 'Avvio API ed Explorer'
    New-Item -ItemType Directory -Force -Path "$root/logs" | Out-Null
    try { $state = Invoke-RestMethod -Uri "$env:MENTOR_EXPLORER_API/status" -TimeoutSec 2 }
    catch {
        $service = Start-Process $python -ArgumentList "-m uvicorn src.lexical.api:app --factory --host 127.0.0.1 --port $ApiPort" `
            -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/logs/api.out.log" `
            -RedirectStandardError "$root/logs/api.err.log"
        $state = Wait-Endpoint "$env:MENTOR_EXPLORER_API/status" $service
    }
    try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:$ExplorerPort/_stcore/health" -TimeoutSec 2 }
    catch {
        $ui = Start-Process $python -ArgumentList "-m streamlit run demo/explorer.py --server.address 127.0.0.1 --server.port $ExplorerPort --server.headless true" `
            -WindowStyle Hidden -PassThru -RedirectStandardOutput "$root/logs/ui.out.log" `
            -RedirectStandardError "$root/logs/ui.err.log"
        $null = Wait-Endpoint "http://127.0.0.1:$ExplorerPort/_stcore/health" $ui
    }
    Write-Host "Explorer http://127.0.0.1:$ExplorerPort"
    Write-Host "API $env:MENTOR_EXPLORER_API/status"
    $state | ConvertTo-Json -Depth 5
}
catch {
    throw "Fase $phase. $($_.Exception.Message) Controllare i prerequisiti e i log in $root/logs."
}
