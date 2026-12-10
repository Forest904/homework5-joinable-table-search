[CmdletBinding()]
param([Parameter(Mandatory)] [string] $Destination)

$ErrorActionPreference = 'Stop'
$packageFiles = @('Avvia.cmd', 'Genera-Descrizioni.ps1', 'compose.yml', 'gpu.yml', 'Dockerfile',
    'run.sh', 'server.example.json', 'README.md') | ForEach-Object { Join-Path $PSScriptRoot $_ }
$packageFiles += Join-Path $PSScriptRoot '../../src/semantic/descriptions.py'
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::Open(
    $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Destination),
    [System.IO.Compression.ZipArchiveMode]::Create
)
try {
    foreach ($path in $packageFiles) {
        $file = Get-Item -LiteralPath $path
        [void][System.IO.Compression.ZipFileExtensions]::CreateEntryFromFile(
            $archive, $file.FullName, "Mentor-Descrizioni/$($file.Name)"
        )
    }
} finally {
    $archive.Dispose()
}
