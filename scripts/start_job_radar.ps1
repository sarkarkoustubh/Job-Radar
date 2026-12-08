param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$NoBrowser
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Path $PSScriptRoot -Parent
Set-Location -Path $RepoRoot

$PythonExe = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    Write-Error "Python virtual environment not found at $PythonExe"
    exit 1
}

$env:PYTHONPATH = Join-Path $RepoRoot "backend"
$Url = "http://${BindHost}:${Port}"

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "  Job Radar - Recruitment Scanner & Eligibility Engine" -ForegroundColor Cyan
Write-Host "  App URL : $Url" -ForegroundColor Green
Write-Host "  API Docs: $Url/docs" -ForegroundColor DarkGray
Write-Host "  Press Ctrl+C to stop the server." -ForegroundColor Yellow
Write-Host "============================================================" -ForegroundColor Cyan

if (-not $NoBrowser) {
    Start-Job -ScriptBlock {
        param($TargetUrl)
        Start-Sleep -Seconds 2
        Start-Process $TargetUrl
    } -ArgumentList $Url | Out-Null
}

& $PythonExe -m uvicorn app.main:app --host $BindHost --port $Port
