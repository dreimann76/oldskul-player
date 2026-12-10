<#
.SYNOPSIS
    Bootstrap OldSkul Player: create .venv, install runtime + dev dependencies.

.DESCRIPTION
    Idempotent. Re-running is safe; it will only upgrade pip and ensure
    dependencies are present. Auto-detects an interpreter matching the
    project's requires-python (3.11-3.13); prefers the py launcher, then
    versioned 'python3.x' executables, then plain 'python'.

.EXAMPLE
    .\scripts\setup.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

# Resolve project root (parent of this script's directory)
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $ProjectRoot

Write-Host "OldSkul Player setup" -ForegroundColor Cyan
Write-Host ("Project root: " + $ProjectRoot)

# Pick a Python that satisfies the project's requires-python (>=3.11,<3.14).
# The py launcher is probed first because it reads the install registry and
# therefore finds interpreters regardless of the current PATH. No
# machine-specific paths are hardcoded here, so this works on any machine.
$MinVersion = [version]"3.11"
$MaxVersion = [version]"3.13.99"

function Get-PythonVersion([string]$exe, [string[]]$prefixArgs) {
    try {
        $out = & $exe @prefixArgs -c "import sys; print('%d.%d' % sys.version_info[:2])" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        return [version]($out | Select-Object -First 1)
    } catch {
        return $null
    }
}

$Python = $null
$PythonArgs = @()

$candidates = @(
    @{ Exe = "py"; Args = @("-3.11") },
    @{ Exe = "py"; Args = @("-3.12") },
    @{ Exe = "py"; Args = @("-3.13") },
    @{ Exe = "python3.11"; Args = @() },
    @{ Exe = "python3.12"; Args = @() },
    @{ Exe = "python3.13"; Args = @() },
    @{ Exe = "python"; Args = @() }
)

foreach ($candidate in $candidates) {
    $cmd = Get-Command $candidate.Exe -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }

    $version = Get-PythonVersion $cmd.Source $candidate.Args
    if (-not $version) { continue }

    if ($version -lt $MinVersion -or $version -ge $MaxVersion) {
        Write-Host ("Skipping Python " + $version + " at " + $cmd.Source + " (need 3.11-3.13)") -ForegroundColor DarkGray
        continue
    }

    $Python = $cmd.Source
    $PythonArgs = $candidate.Args
    break
}

if (-not $Python) {
    throw "No Python 3.11-3.13 found. Install one (e.g. 'winget install Python.Python.3.12') and re-run."
}

$PyVersion = & $Python @PythonArgs --version 2>&1
Write-Host ("Using Python: " + $Python + " " + ($PythonArgs -join " "))
Write-Host ("  " + $PyVersion)

# Create .venv if missing
$VenvDir = Join-Path $ProjectRoot ".venv"
if (-not (Test-Path $VenvDir)) {
    Write-Host "Creating virtual environment at .venv" -ForegroundColor Yellow
    & $Python @PythonArgs -m venv $VenvDir
} else {
    Write-Host "Virtual environment already present"
}

$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    throw "Venv python.exe not found at $VenvPython"
}

# Upgrade pip + install dependencies
Write-Host "Upgrading pip" -ForegroundColor Yellow
& $VenvPython -m pip install --upgrade pip | Out-Host

Write-Host "Installing runtime dependencies" -ForegroundColor Yellow
& $VenvPython -m pip install -r (Join-Path $ProjectRoot "requirements.txt") | Out-Host

if (Test-Path (Join-Path $ProjectRoot "requirements-dev.txt")) {
    Write-Host "Installing dev dependencies" -ForegroundColor Yellow
    & $VenvPython -m pip install -r (Join-Path $ProjectRoot "requirements-dev.txt") | Out-Host
}

Write-Host "Installing oldskul in editable mode" -ForegroundColor Yellow
& $VenvPython -m pip install -e (Join-Path $ProjectRoot ".") | Out-Host

Write-Host ""
Write-Host "Setup complete." -ForegroundColor Green
Write-Host "  Run the app:  .\scripts\run.ps1"
Write-Host "  Run tests:    .\.venv\Scripts\Activate.ps1 ; pytest -v"
