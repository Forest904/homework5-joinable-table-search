param(
    [switch]$AuthorizeCostly,
    [string]$Root = 'results/benchmarks/raw/m5/v1',
    [double]$MinFreeGiB = 4
)
$ErrorActionPreference = 'Stop'
if (-not $AuthorizeCostly) {
    throw 'Preparazione M5 costosa: usare -AuthorizeCostly solo dopo autorizzazione.'
}
$projectRoot = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
Set-Location -LiteralPath $projectRoot
$pythonM5 = Join-Path $projectRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $pythonM5)) { throw 'Interprete .venv non trovato.' }
if (Test-Path -LiteralPath $Root) {
    throw 'Cartella run gia presente: conservarla e scegliere un nuovo -Root. Non ripetere un run concluso.'
}
$freeM5GiB = (Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory * 1024 / 1GB
if ($freeM5GiB -lt $MinFreeGiB) {
    throw "RAM libera $([math]::Round($freeM5GiB, 2)) GiB: liberare almeno $MinFreeGiB GiB prima del run."
}
& $pythonM5 -c "from elasticsearch import Elasticsearch; c=Elasticsearch('http://localhost:9200',max_retries=0,request_timeout=35); h=c.cluster.health(wait_for_status='green',timeout='30s'); assert not h['timed_out'] and h['status']=='green', 'Elasticsearch non pronto'"
if ($LASTEXITCODE -ne 0) { throw 'Elasticsearch non pronto: avviare Docker e il servizio del progetto.' }

Write-Host '1/4: selezione query, top-10 full e pacchetti annotatori.'
& $pythonM5 -m experiments.effectiveness prepare --output "$Root/annotations" --authorize-costly
if ($LASTEXITCODE -ne 0) { throw 'Preparazione annotazioni fallita; artefatti parziali conservati.' }
Write-Host '2/4: congela il piano E02-E05. Nessun benchmark esteso avviato.'
& $pythonM5 -m experiments.efficiency plan --queries "$Root/annotations/queries.json" --output "$Root/plan.json"
if ($LASTEXITCODE -ne 0) { throw 'Creazione piano fallita.' }
Write-Host '3/4: copie esatte 10k/100k per Brute Force, senza modificare M2.'
& $pythonM5 -m experiments.efficiency prepare-baselines --output "$Root/baselines" --authorize-costly
if ($LASTEXITCODE -ne 0) { throw 'Preparazione baseline fallita; nessuna campagna avviata.' }
Write-Host '4/4: pilot di UNA query sul 10k, una ripetizione, nessun warm-up.'
& $pythonM5 -m experiments.efficiency run --plan "$Root/plan.json" --baselines "$Root/baselines" --output "$Root/pilot" --pilot --authorize-costly
if ($LASTEXITCODE -ne 0) { throw 'Pilot fallito: leggere il log prima di procedere.' }
Write-Host "Concluso. Riportare il completamento: $Root/annotations/manifest.json e $Root/pilot/manifest.json."
Write-Host 'La campagna estesa resta da autorizzare dopo la revisione del pilot.'
