[CmdletBinding()]
param(
    [Parameter(Mandatory)] [string] $Config,
    [switch] $Pilot,
    [string] $IdentitaSSH,
    [string] $ConfigurazioneSSH
)
$ErrorActionPreference = 'Stop'
$settings = Get-Content -Raw -LiteralPath $Config | ConvertFrom-Json
if ($settings.ssh -notmatch '^[A-Za-z0-9_][A-Za-z0-9_.-]*@[A-Za-z0-9][A-Za-z0-9.-]*$') {
    throw 'Usare il formato utente@host per SSH.'
}
$port = 22
if ($settings.sshPort) {
    if ($settings.sshPort -notmatch '^[0-9]{1,5}$' -or
        [int]$settings.sshPort -lt 1 -or [int]$settings.sshPort -gt 65535) {
        throw 'Porta SSH non valida.'
    }
    $port = [int]$settings.sshPort
}
$connection = @('-o', 'ServerAliveInterval=20', '-o', 'ServerAliveCountMax=3')
if ($ConfigurazioneSSH) {
    $connection += @('-F', (Get-Item -LiteralPath $ConfigurazioneSSH).FullName)
}
if ($IdentitaSSH) {
    $connection += @('-o', 'IdentitiesOnly=yes', '-i', (Get-Item -LiteralPath $IdentitaSSH).FullName)
}
foreach ($name in @('remotePackage', 'input', 'output')) {
    if ($settings.$name -notmatch '^/[A-Za-z0-9_./-]+$') {
        throw "Percorso WSL assoluto senza spazi richiesto per $name."
    }
}
foreach ($name in @('model', 'ollamaImage')) {
    if ($settings.$name -notmatch '^[A-Za-z0-9][A-Za-z0-9_./:@-]+$') {
        throw "Impostazione non valida: $name."
    }
}
$digest = '-'
if ($settings.modelDigest) {
    if ($settings.modelDigest -notmatch '^[a-f0-9]{64}$') {
        throw 'Digest Ollama richiesto in esadecimale a 64 caratteri.'
    }
    $digest = $settings.modelDigest
}
$backend = if ($settings.gpu) { 'gpu' } else { 'cpu' }
$mode = if ($Pilot) { 'pilot' } else { 'run' }
$inputMode = if ($settings.inputMode) { $settings.inputMode } else { 'legacy' }
if ($inputMode -notin @('legacy', 'equivalent', 'curated')) { throw 'Modalita input sconosciuta.' }
$files = @('compose.yml', 'gpu.yml', 'Dockerfile', 'run.sh') | ForEach-Object { Join-Path $PSScriptRoot $_ }
$worker = Join-Path $PSScriptRoot 'descriptions.py'
if (-not (Test-Path -LiteralPath $worker -PathType Leaf)) {
    $worker = Join-Path $PSScriptRoot '../../src/semantic/descriptions.py'
}
$files += $worker
$fileHashes = (Get-FileHash -LiteralPath $files -Algorithm SHA256).Hash -join ''
$version = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::ASCII.GetBytes($fileHashes)
    )
).Replace('-', '').Substring(0, 16).ToLowerInvariant()
$remote = "$($settings.remotePackage)/$version"
& ssh @connection -p $port $settings.ssh "mkdir -p '$remote'"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
& scp @connection -P $port @files "$($settings.ssh):$remote/"
if ($LASTEXITCODE) { exit $LASTEXITCODE }
$arguments = "'$($settings.input)' '$($settings.output)' '$($settings.ollamaImage)' '$($settings.model)' '$digest' '$backend' '$mode' '$inputMode'"
$remoteCommand = "cd '$remote' && tr -d '\r' < run.sh | bash -s -- $arguments"
& ssh @connection -p $port $settings.ssh $remoteCommand
exit $LASTEXITCODE
