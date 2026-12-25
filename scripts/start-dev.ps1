$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$BackendPython = Join-Path $Root 'backend\.venv\Scripts\python.exe'
$NodeCommand = (Get-Command node.exe -ErrorAction Stop).Source
$RuntimeRoot = Join-Path $Root 'var\runtime'
$LogRoot = Join-Path $Root 'var\logs'
$PidFile = Join-Path $RuntimeRoot 'dev-services.json'

if (-not (Test-Path -LiteralPath $BackendPython)) { throw 'Run scripts\setup.ps1 first.' }
if (Test-Path -LiteralPath $PidFile) { throw 'VeriForge AI service PID file exists. Run scripts\stop-dev.ps1 and inspect processes first.' }
New-Item -ItemType Directory -Force -Path $RuntimeRoot, $LogRoot | Out-Null
$env:LAKEGUARD_DATA_DIR = Join-Path $Root 'var'
$env:LAKEGUARD_BIND_HOST = '127.0.0.1'
$env:LAKEGUARD_API_PORT = '8000'
$env:LAKEGUARD_ALLOWED_ORIGIN = 'http://127.0.0.1:3000'
if (-not $env:LAKEGUARD_PROVIDER -and -not $env:LAKEGUARD_AGENT_PROVIDER) {
    $env:LAKEGUARD_PROVIDER = 'rules'
}

& $BackendPython -m lakeguard.cli init --data-dir $env:LAKEGUARD_DATA_DIR
if ($LASTEXITCODE -ne 0) { throw "VeriForge AI initialization failed ($LASTEXITCODE)." }

$Services = @()
$Api = Start-Process -FilePath $BackendPython `
    -ArgumentList @('-m', 'uvicorn', 'lakeguard.api.app:app', '--host', '127.0.0.1', '--port', '8000') `
    -WorkingDirectory (Join-Path $Root 'backend') `
    -RedirectStandardOutput (Join-Path $LogRoot 'api.stdout.log') `
    -RedirectStandardError (Join-Path $LogRoot 'api.stderr.log') `
    -WindowStyle Hidden -PassThru
$Services += [pscustomobject]@{ name = 'api'; pid = $Api.Id; started = $Api.StartTime.ToUniversalTime().ToString('o') }

$Worker = Start-Process -FilePath $BackendPython `
    -ArgumentList @('-m', 'lakeguard.worker') `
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
Write-Output 'VeriForge AI services started on loopback: http://127.0.0.1:3000 (web), http://127.0.0.1:8000 (API).'
Write-Output "Logs: $LogRoot"
Write-Output 'Bootstrap secret file: var\bootstrap.secret (read locally; never paste it into chat).'
