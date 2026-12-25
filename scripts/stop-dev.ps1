$ErrorActionPreference = 'Stop'
$Root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$PidFile = Join-Path $Root 'var\runtime\dev-services.json'
if (-not (Test-Path -LiteralPath $PidFile)) {
    Write-Output 'No VeriForge AI development service record was found.'
    exit 0
}

$Services = Get-Content -LiteralPath $PidFile -Raw | ConvertFrom-Json
function ConvertTo-LakeGuardUtcTime($Value) {
    if ($Value -is [datetime]) { return $Value.ToUniversalTime() }
    return [datetime]::Parse([string]$Value, [Globalization.CultureInfo]::InvariantCulture,
        [Globalization.DateTimeStyles]::RoundtripKind).ToUniversalTime()
}
$WorkerService = $Services | Where-Object { $_.name -eq 'worker' } | Select-Object -First 1
if ($WorkerService) {
    $WorkerProcess = Get-Process -Id ([int]$WorkerService.pid) -ErrorAction SilentlyContinue
    if ($WorkerProcess -and $WorkerProcess.ProcessName -eq 'python' -and
        $WorkerProcess.StartTime.ToUniversalTime() -eq (ConvertTo-LakeGuardUtcTime $WorkerService.started)) {
        $StopRequest = Join-Path $Root 'var\runtime\worker-stop.request'
        Set-Content -LiteralPath $StopRequest -Value 'stop' -Encoding utf8
        if (-not $WorkerProcess.WaitForExit(180000)) {
            throw 'The worker is still finishing a job. Services remain running. Retry shutdown after it finishes.'
        }
        Write-Output 'VeriForge AI worker stopped after finishing active jobs.'
    }
}
foreach ($Service in $Services) {
    if ($Service.name -eq 'worker') { continue }
    try {
        $Process = Get-Process -Id ([int]$Service.pid) -ErrorAction Stop
        $CurrentStart = $Process.StartTime.ToUniversalTime()
        $RecordedStart = ConvertTo-LakeGuardUtcTime $Service.started
        if ($CurrentStart -eq $RecordedStart -and $Process.ProcessName -in @('python', 'node')) {
            Stop-Process -Id $Process.Id -ErrorAction Stop
            Write-Output "Stopped VeriForge AI $($Service.name) process $($Service.pid)."
        }
        else {
            Write-Output "Skipped changed or reused PID $($Service.pid) for $($Service.name)."
        }
    }
    catch [Microsoft.PowerShell.Commands.ProcessCommandException] {
        Write-Output "VeriForge AI $($Service.name) process is already stopped."
    }
    catch {
        Write-Output "Could not stop VeriForge AI $($Service.name): $($_.Exception.Message)"
    }
}
Remove-Item -LiteralPath $PidFile -Force
