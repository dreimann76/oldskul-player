<#
.SYNOPSIS
    Launch OldSkul Player.

.DESCRIPTION
    Activates the project's .venv (creating it via setup.ps1 if needed) and
    starts the application as `python -m oldskul`.

.EXAMPLE
    .\scripts\run.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $ProjectRoot

$VenvDir = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Virtual environment not found; running setup.ps1 first" -ForegroundColor Yellow
    & (Join-Path $ScriptDir "setup.ps1")
}

# Belt-and-suspenders: ensure src/ is on sys.path even if the editable install
# is missing or stale. Harmless when the package is installed; required when it isn't.
$env:PYTHONPATH = (Join-Path $ProjectRoot "src")

Write-Host "Launching OldSkul Player" -ForegroundColor Cyan
& $VenvPython -m oldskul @args
