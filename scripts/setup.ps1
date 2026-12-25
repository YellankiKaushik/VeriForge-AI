$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$ToolingPython = Join-Path $Root '.tooling\uv-env\Scripts\python.exe'
$UvExe = Join-Path $Root '.tooling\uv-env\Scripts\uv.exe'
$NodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$NpmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue

if (-not (Test-Path -LiteralPath $ToolingPython)) {
    $PythonCandidates = @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'),
        'C:\Python311\python.exe'
    )
    $PythonExe = $PythonCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if (-not $PythonExe) {
        throw 'Python 3.11 is required. Install it locally and rerun scripts\setup.ps1.'
    }
    & $PythonExe -m venv (Join-Path $Root '.tooling\uv-env')
    if ($LASTEXITCODE -ne 0) { throw "Python venv creation failed ($LASTEXITCODE)." }
    & $ToolingPython -m pip install --disable-pip-version-check uv
    if ($LASTEXITCODE -ne 0) { throw "Project-local uv install failed ($LASTEXITCODE)." }
}

if (-not (Test-Path -LiteralPath $UvExe)) { throw 'Project-local uv executable was not created.' }
if (-not $NodeCommand -or -not $NpmCommand) { throw 'Node.js 20.9+ and npm are required.' }
$NodeVersion = (& $NodeCommand.Source --version).TrimStart('v')
if ([version]$NodeVersion -lt [version]'20.9.0') { throw "Node.js $NodeVersion is too old." }

$env:UV_CACHE_DIR = Join-Path $Root '.uv-cache'
& $UvExe sync --project (Join-Path $Root 'backend') --locked --group dev
if ($LASTEXITCODE -ne 0) { throw "Python dependency sync failed ($LASTEXITCODE)." }
Push-Location (Join-Path $Root 'frontend')
try {
    & $NpmCommand.Source ci
    if ($LASTEXITCODE -ne 0) { throw "Frontend dependency install failed ($LASTEXITCODE)." }
}
finally {
    Pop-Location
}
Write-Output 'VeriForge AI development dependencies are installed in project-local environments.'
