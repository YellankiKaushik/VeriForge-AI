$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$BackendPython = Join-Path $Root 'backend\.venv\Scripts\python.exe'
$NodeCommand = (Get-Command node.exe -ErrorAction Stop).Source
$RuntimeRoot = Join-Path $Root 'var\runtime'
$LogRoot = Join-Path $Root 'var\logs'
$PidFile = Join-Path $RuntimeRoot 'dev-services.json'

if (-not (Test-Path -LiteralPath $BackendPython)) { throw 'Run scripts\setup.ps1 first.' }
if (Test-Path -LiteralPath $PidFile) { throw 'VeriForge AI service PID file exists. Run scripts\stop-dev.ps1 and inspect processes first.' }
if (Get-NetTCPConnection -State Listen -LocalPort 3000,8000 -ErrorAction SilentlyContinue) {
    throw 'Port 3000 or 8000 is already in use. Inspect the owning process before starting.'
}
if ($env:VERIFORGE_BOOTSTRAP_SECRET -or $env:LAKEGUARD_BOOTSTRAP_SECRET) {
    throw 'Remove bootstrap secret environment overrides and use the private workspace secret file.'
}
& $BackendPython -m veriforge.workspace
if ($LASTEXITCODE -ne 0) { throw 'Workspace ownership check failed.' }
New-Item -ItemType Directory -Force -Path $RuntimeRoot, $LogRoot | Out-Null
$env:VERIFORGE_DATA_DIR = Join-Path $Root 'var'
$env:VERIFORGE_BIND_HOST = '127.0.0.1'
$env:VERIFORGE_API_PORT = '8000'
$env:VERIFORGE_ALLOWED_ORIGIN = 'http://127.0.0.1:3000'
if (-not $env:VERIFORGE_PROVIDER -and -not $env:VERIFORGE_AGENT_PROVIDER) {
    $env:VERIFORGE_PROVIDER = 'rules'
}

& $BackendPython -m veriforge.cli init --data-dir $env:VERIFORGE_DATA_DIR
if ($LASTEXITCODE -ne 0) { throw "VeriForge AI initialization failed ($LASTEXITCODE)." }

$Services = @()
$Api = Start-Process -FilePath $BackendPython `
    -ArgumentList @('-m', 'uvicorn', 'veriforge.api.app:app', '--host', '127.0.0.1', '--port', '8000') `
    -WorkingDirectory (Join-Path $Root 'backend') `
    -RedirectStandardOutput (Join-Path $LogRoot 'api.stdout.log') `
    -RedirectStandardError (Join-Path $LogRoot 'api.stderr.log') `
    -WindowStyle Hidden -PassThru
$Services += [pscustomobject]@{ name = 'api'; pid = $Api.Id; started = $Api.StartTime.ToUniversalTime().ToString('o') }

$Worker = Start-Process -FilePath $BackendPython `
    -ArgumentList @('-m', 'veriforge.worker') `
    -WorkingDirectory (Join-Path $Root 'backend') `
    -RedirectStandardOutput (Join-Path $LogRoot 'worker.stdout.log') `
    -RedirectStandardError (Join-Path $LogRoot 'worker.stderr.log') `
    -WindowStyle Hidden -PassThru
$Services += [pscustomobject]@{ name = 'worker'; pid = $Worker.Id; started = $Worker.StartTime.ToUniversalTime().ToString('o') }

$NextCli = Join-Path $Root 'frontend\node_modules\next\dist\bin\next'
$Web = Start-Process -FilePath $NodeCommand `
    -ArgumentList @('"' + $NextCli + '"', 'dev', '--hostname', '127.0.0.1', '--port', '3000') `
    -WorkingDirectory (Join-Path $Root 'frontend') `
    -RedirectStandardOutput (Join-Path $LogRoot 'web.stdout.log') `
    -RedirectStandardError (Join-Path $LogRoot 'web.stderr.log') `
    -WindowStyle Hidden -PassThru
$Services += [pscustomobject]@{ name = 'web'; pid = $Web.Id; started = $Web.StartTime.ToUniversalTime().ToString('o') }

$Services | ConvertTo-Json | Set-Content -LiteralPath $PidFile -Encoding utf8
Write-Output "Workspace: $Root"
Write-Output "Runtime data: $env:VERIFORGE_DATA_DIR"
Write-Output 'VeriForge AI services started on loopback: http://127.0.0.1:3000 (web), http://127.0.0.1:8000 (API).'
Write-Output "Logs: $LogRoot"
Write-Output 'Bootstrap secret file: var\bootstrap.secret (read locally; never paste it into chat).'
