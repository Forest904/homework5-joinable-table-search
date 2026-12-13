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
    [switch]$Audit,
    [switch]$BuildOnly,
    [switch]$OpenBrowser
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

function Start-ExplorerService {
    param([int]$Port, [string]$Endpoint, [string]$VersionProperty, [string]$Arguments,
          [string]$OwnedCommand, [string]$LogName)
    $uri = "http://127.0.0.1:$Port/$Endpoint"
    $running = $null
    try { $running = Invoke-RestMethod -Uri $uri -TimeoutSec 2 } catch {}
    if ($running -and $running.$VersionProperty -eq 2) { return $running }

    $listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
    foreach ($listener in ($listeners | Sort-Object OwningProcess -Unique)) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId = $($listener.OwningProcess)"
        $parent = if ($process) { Get-CimInstance Win32_Process -Filter "ProcessId = $($process.ParentProcessId)" }
        if ($process.CommandLine -notmatch $OwnedCommand -or
            ($process.ExecutablePath -ine $python -and
             ($parent.ExecutablePath -ine $python -or $parent.CommandLine -notmatch $OwnedCommand))) {
            throw "La porta $Port è occupata da un altro servizio. Indicare una porta libera."
        }
        Stop-Process -Id $process.ProcessId
        Wait-Process -Id $process.ProcessId -Timeout 8 -ErrorAction SilentlyContinue
    }
    $service = Start-Process $python -ArgumentList $Arguments -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput "$root/logs/$LogName.out.log" -RedirectStandardError "$root/logs/$LogName.err.log"
    $health = Wait-Endpoint $uri $service
    if ($health.$VersionProperty -ne 2) { throw "Versione inattesa del servizio sulla porta $Port." }
    return $health
}

$fullLock = $null
try {
    if ($Scope -eq 'full' -and ($BuildOnly -or $Generation)) {
        if (-not $PSBoundParameters.ContainsKey('ReserveBytes')) {
            $config = Get-Content -LiteralPath 'config/lexical-full.json' -Raw | ConvertFrom-Json
            $ReserveBytes = [long]$config.reserve_bytes
        }
        if ($ReserveBytes -le 0) {
            throw 'Impostare reserve_bytes in config/lexical-full.json o passare -ReserveBytes con un valore positivo.'
        }
    }
    if ($BuildOnly -and $Scope -eq 'full' -and -not $Generation) {
        if ($Source -or $Archive -or $RawSha256) {
            throw 'Per un input personalizzato indicare anche -Generation.'
        }
        $inventory = Get-Content -LiteralPath 'results/statistics/discovery-full.json' -Raw | ConvertFrom-Json
        $Source = 'data/raw/tables.json'
        if (-not (Test-Path -LiteralPath $Source -PathType Leaf)) {
            throw "File raw mancante: collocare tables.json in $Source nella repository."
        }
        if (-not $inventory.scan.complete_scan -or
            (Get-Item -LiteralPath $Source).Length -ne $inventory.scan.scanned_bytes) {
            throw "Dimensione di $Source diversa da quella del corpus full nell'inventario."
        }
        $RawSha256 = $inventory.scan.source_sha256

        $directory = New-Item -ItemType Directory -Force -Path $root
        $lockPath = Join-Path $directory.FullName '.full-build.lock'
        try {
            $fullLock = [System.IO.File]::Open($lockPath, 'OpenOrCreate', 'ReadWrite', 'None')
        }
        catch [System.IO.IOException] {
            throw "Impossibile acquisire il lock full ($lockPath). Verificare se una build automatica e gia in corso."
        }
        $number = 0L
        foreach ($entry in Get-ChildItem -LiteralPath $root -Force) {
            if ($entry.Name -match '^mentor-full-(\d+)$') {
                $number = [Math]::Max($number, [long]$Matches[1])
            }
        }
        $Generation = 'mentor-full-{0:D2}' -f ($number + 1)
        Write-Host "Generazione selezionata: $Generation"
    }
    if ($BuildOnly -and -not $Generation) { throw 'Con -BuildOnly indicare -Generation.' }
    if ($Generation -and $Scope -eq 'full') {
        if ($RawSha256.Trim() -notmatch '^[0-9a-f]{64}$') {
            throw 'Per il full indicare uno SHA-256 di 64 cifre esadecimali.'
        }
        Write-Host "Soglia di spazio libero per la build: $ReserveBytes byte"
        $RawSha256 = $RawSha256.Trim().ToLowerInvariant()
        if (-not $Source) { $Source = 'data/raw/tables.json' }
        if (-not $Archive -and -not (Test-Path -LiteralPath $Source -PathType Leaf)) {
            throw "File raw non trovato: $Source"
        }
    }
    if (-not (Test-Path -LiteralPath $python)) {
        & (Join-Path (Split-Path $PSScriptRoot -Parent) 'Setup-Repo.ps1')
    }
    Invoke-Checked $python @('-c', "import sys, duckdb, pyarrow, elasticsearch, httpx, starlette, uvicorn; assert sys.version_info[:2] == (3, 12)")
    $phase = 'avvio Elasticsearch'
    try {
        Write-Host "Elasticsearch: $env:MENTOR_ELASTIC_URL"
        if (-not $UseRunningElastic) { Invoke-Checked docker @('compose', 'up', '-d', 'elasticsearch') }
        if ($Generation) {
            $elastic = Wait-Endpoint "$env:MENTOR_ELASTIC_URL/"
            if ($elastic.version.number -notlike '8.19.*') { throw 'Serve Elasticsearch 8.19.x.' }
            $null = Wait-Endpoint "$env:MENTOR_ELASTIC_URL/_cluster/health"
        }
    }
    catch {
        if ($Generation) { throw }
        Write-Warning 'Elasticsearch indisponibile. Explorer puo aprire il catalogo attivo.'
    }
    $base = @('-m', 'src.lexical', '--root', $root, '--url', $env:MENTOR_ELASTIC_URL, '--progress')

    if ($Generation) {
        if (-not $Source) {
            if ($Scope -eq 'fixture') { $Source = 'data/synthetic/v2_tables.jsonl' }
            elseif ($Scope -eq 'full') { $Source = 'data/raw/tables.json' }
            else { throw 'Per il campione indicare -Source e -Selection.' }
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
        if ($BuildOnly) {
            Write-Host "Generazione verificata e pronta per l'attivazione: $root/$Generation"
            return
        }
        $phase = 'Attivazione generazione'
        Invoke-Checked $python ($base + @('activate', $Generation))
    }

    $phase = 'Avvio API ed Explorer'
    New-Item -ItemType Directory -Force -Path "$root/logs" | Out-Null
    $state = Start-ExplorerService -Port $ApiPort -Endpoint 'status' -VersionProperty 'api_version' -LogName 'api' `
        -Arguments "-m uvicorn src.lexical.api:app --factory --host 127.0.0.1 --port $ApiPort" `
        -OwnedCommand "uvicorn\s+src\.lexical\.api:app\s.*--port\s+${ApiPort}(?:\s|$)"
    $null = Start-ExplorerService -Port $ExplorerPort -Endpoint 'health' -VersionProperty 'explorer_version' -LogName 'ui' `
        -Arguments "-m uvicorn demo.web:app --factory --host 127.0.0.1 --port $ExplorerPort" `
        -OwnedCommand "(?:uvicorn\s+demo\.web:app\s.*--port|streamlit\s+run\s+demo/explorer\.py\s.*--server\.port)\s+${ExplorerPort}(?:\s|$)"
    Write-Host "Explorer http://127.0.0.1:$ExplorerPort"
    Write-Host "API $env:MENTOR_EXPLORER_API/status"
    $state | ConvertTo-Json -Depth 5
    if ($OpenBrowser) {
        Start-Process "http://127.0.0.1:$ExplorerPort"
    }
}
catch {
    throw "Fase $phase. $($_.Exception.Message)"
}
finally {
    if ($null -ne $fullLock) { $fullLock.Dispose() }
}
