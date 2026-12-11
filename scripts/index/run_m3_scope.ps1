# One explicitly selected costly scope; no automatic progression or index deletion.
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('10k', '100k', 'full')]
    [string]$Scope,
    [switch]$AuthorizeCostly
)

$ErrorActionPreference = 'Stop'
if (-not $AuthorizeCostly) {
    throw 'Explicit authorization required: review docs/ARCHITECTURE.md, then use -AuthorizeCostly for the selected scope only.'
}
$projectRoot = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '..\..'))
$pythonPath = Join-Path $projectRoot '.venv\Scripts\python.exe'
Push-Location -LiteralPath $projectRoot
try {
    & $pythonPath -m src.index.m3 --scope $Scope --authorize-costly
    if ($LASTEXITCODE -ne 0) {
        throw "M3 scope $Scope failed (exit $LASTEXITCODE). Keep indexes, error logs and manifests for diagnosis."
    }
}
finally {
    Pop-Location
}
