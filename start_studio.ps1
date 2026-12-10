$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$venvPython = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$python = if (Test-Path $venvPython) { $venvPython } else { (Get-Command python -ErrorAction Stop).Source }
$distIndex = Join-Path $PSScriptRoot 'frontend\dist\index.html'
if (-not (Test-Path $distIndex)) {
    Push-Location (Join-Path $PSScriptRoot 'frontend')
    try { npm run build } finally { Pop-Location }
}
$logs = Join-Path $PSScriptRoot 'output'
New-Item -ItemType Directory -Force -Path $logs | Out-Null
$studioOut = Join-Path $logs 'studio.stdout.log'
$studioErr = Join-Path $logs 'studio.stderr.log'
$backendOut = Join-Path $logs 'backend.stdout.log'
$backendErr = Join-Path $logs 'backend.stderr.log'
Write-Host "Starting Studio with $python"
$studio = Start-Process -FilePath $python -ArgumentList '-u','-m','ai_clip_studio.server','--port','8788' -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput $studioOut -RedirectStandardError $studioErr
$backend = Start-Process -FilePath $python -ArgumentList '-u','-m','backend.local_studio_api','--port','8790' -WorkingDirectory $PSScriptRoot -PassThru -WindowStyle Hidden -RedirectStandardOutput $backendOut -RedirectStandardError $backendErr
try {
    $ready = $false
    for ($attempt = 0; $attempt -lt 20; $attempt++) {
        if ($studio.HasExited -or $backend.HasExited) { throw 'A server exited during startup.' }
        try {
            $front = Invoke-WebRequest -UseBasicParsing 'http://127.0.0.1:8788/' -TimeoutSec 2
            $health = Invoke-RestMethod 'http://127.0.0.1:8790/api/health' -TimeoutSec 2
            if ($front.StatusCode -eq 200 -and $health.ok) { $ready = $true; break }
        } catch { Start-Sleep -Milliseconds 500 }
    }
    if (-not $ready) {
        Write-Host "Studio PID: $($studio.Id), Backend PID: $($backend.Id)"
        Get-Content $studioOut,$studioErr,$backendOut,$backendErr -ErrorAction SilentlyContinue
        throw 'Localhost health check failed. See server logs in output/.'
    }
    Start-Process 'http://127.0.0.1:8788/'
    Write-Host 'Studio ready at http://127.0.0.1:8788/'
    Wait-Process -Id $studio.Id
} finally {
    if (-not $studio.HasExited) { Stop-Process -Id $studio.Id }
    if (-not $backend.HasExited) { Stop-Process -Id $backend.Id }
}
