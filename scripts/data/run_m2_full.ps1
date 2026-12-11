# Run from any directory; preserve the raw corpus and existing compatible results.
param(
    [string]$Config = (Join-Path $PSScriptRoot '..\..\config\settings.yaml')
)

$ErrorActionPreference = 'Stop'
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
$configPath = (Resolve-Path -LiteralPath $Config).Path
if (-not (Test-Path -LiteralPath $pythonPath -PathType Leaf)) {
    throw "Project interpreter missing: $pythonPath"
}

Push-Location -LiteralPath $projectRoot
try {
    & $pythonPath -m src.data.pipeline --config $configPath --mode full
    if ($LASTEXITCODE -ne 0) {
        throw "M2 preprocessing failed (exit $LASTEXITCODE). Statistics were not started; keep the error and partial output."
    }
    & $pythonPath -m analysis.statistics.generate_statistics --config $configPath --mode full
    if ($LASTEXITCODE -ne 0) {
        throw "M2 profiling failed (exit $LASTEXITCODE). Completed processing artifacts are preserved."
    }
    Write-Output 'M2 full run finished. Review data/processed/m2/v1/full/manifest.json and results/statistics/m2/full/summary.json.'
}
finally {
    Pop-Location
}
