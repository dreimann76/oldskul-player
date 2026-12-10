<#
.SYNOPSIS
    Smoke-test the built OldSkul Player executable.

.DESCRIPTION
    Launches dist\oldskul.exe, waits for its main window to appear, and
    exits non-zero if it never does. This catches packaging failures that
    unit tests cannot see - most importantly the frozen app dying at
    startup because a runtime-resolved resource (themes, SVG assets,
    Qt plugins) was not bundled.

    The unit suite runs against the source tree and stays green even when
    the build is completely broken; this script runs the artefact itself.

    If the exe crashes during startup, the script detects the PyInstaller
    error dialog, reports it, closes it, and exits 1 - it does not leave a
    dialog on screen.

    The timeout defaults to 120s rather than something tighter because the
    first launch of a freshly built, unsigned ~54 MB exe can be held up by
    a Windows Defender scan - the process is alive but no window appears
    until the scan finishes. Subsequent launches are quick.

.EXAMPLE
    .\scripts\smoke.ps1

.EXAMPLE
    .\scripts\smoke.ps1 -TimeoutSec 300
#>
[CmdletBinding()]
param(
    [int]$TimeoutSec = 120,
    [ValidateSet("classic", "skull")]
    [string]$Presentation = "classic",
    # Which executable to test.  The default is the development build
    # in dist\; the release candidate is a folder, and its executable
    # is named here.
    [string]$Exe = ""
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $ProjectRoot

if (-not $Exe) {
    $Exe = Join-Path $ProjectRoot "dist\oldskul.exe"
} else {
    $Exe = (Resolve-Path $Exe).Path
}

# The window title identifies which presentation actually came up. In
# skull mode that also proves the artwork and its layout were found in
# the bundle - a failed load falls back to the conventional window.
#
# The classic title must match exactly, so a skull window does not
# count as a classic one. The skull title is matched as a prefix:
# Windows appends the application display name to the caption, so it
# comes back as "OldSkul Player - Skull Relic - OldSkul Player".
$ExpectedTitle = if ($Presentation -eq "skull") {
    "OldSkul Player - Skull Relic"
} else {
    "OldSkul Player"
}

function Test-WindowTitle {
    param([string]$Title)
    if ($Presentation -eq "skull") {
        return $Title -like "$ExpectedTitle*"
    }
    return $Title -eq $ExpectedTitle
}

Write-Host "OldSkul Player exe smoke test" -ForegroundColor Cyan
Write-Host ("Exe: " + $Exe)
Write-Host ("Presentation: " + $Presentation)

if (-not (Test-Path $Exe)) {
    throw "Executable not found. Run .\scripts\build.ps1 first."
}

# Note any already-running instances so we neither mistake one for ours nor
# kill something the user started. Only the processes we launch are stopped.
$preExisting = @(Get-Process -Name "oldskul" -ErrorAction SilentlyContinue | ForEach-Object { $_.Id })

# The player refuses to start a second copy of itself: it finds the one that
# is running, asks it to come to the front, and quits. That is right for the
# user, and wrong for a smoke test - which must run even while the user's own
# player is going. The scope environment variable gives this run its own
# identity, so the two are two players as far as the lock is concerned.
#
# The settings are redirected too, for the same reason: the smoke test must
# not write over the session the user's own player is in the middle of.
#
# Both have to be in the *environment* of the child process, so they are set
# for this shell before the exe is started.
$env:OLDSKUL_INSTANCE_SCOPE = "smoke-test"
$smokeConfig = Join-Path ([System.IO.Path]::GetTempPath()) ("oldskul-smoke-" + [System.Guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Force -Path $smokeConfig | Out-Null
$env:OLDSKUL_CONFIG_DIR = $smokeConfig

Write-Host "Launching..." -ForegroundColor Yellow
$launcher = Start-Process -FilePath $Exe -ArgumentList @("--presentation", $Presentation) -PassThru

# A PyInstaller onefile exe is a two-stage process: the parent extracts the
# bundle and a child does the real work. The child owns the window, so wait
# for a process with a window handle rather than for $launcher itself.
#
# The title must match exactly. A PyInstaller crash dialog also belongs to
# the "oldskul" process but is titled "Unhandled exception in script" -
# matching loosely would score a crashed app as a pass.
$deadline = (Get-Date).AddSeconds($TimeoutSec)
$window = $null
$crash = $null
$died = $false
$polls = 0
while ((Get-Date) -lt $deadline) {
    $window = Get-Process -Name "oldskul" -ErrorAction SilentlyContinue |
        Where-Object {
            (Test-WindowTitle $_.MainWindowTitle) -and
            ($preExisting -notcontains $_.Id)
        } |
        Select-Object -First 1
    if ($window) { break }

    # Give the process a moment to register before drawing conclusions.
    $polls++
    if ($polls -ge 4) {
        $ours = @(Get-Process -Name "oldskul" -ErrorAction SilentlyContinue |
            Where-Object { $preExisting -notcontains $_.Id })

        # A window that is not our app's is a PyInstaller error dialog
        # ("Unhandled exception in script"). It is modal, so the process stays
        # alive and the timeout would otherwise be waited out in full.
        $dialog = $ours |
            Where-Object { $_.MainWindowTitle -ne "" -and -not (Test-WindowTitle $_.MainWindowTitle) } |
            Select-Object -First 1
        if ($dialog) { $crash = $dialog; break }

        # Every process exited without ever showing a window.
        if ($ours.Count -eq 0) { $died = $true; break }
    }

    Start-Sleep -Milliseconds 500
}

function Stop-OldSkulProcesses {
    # Stop only what this script started: the launcher, its child, and any
    # other new "oldskul" process. Never touch pre-existing instances.
    $ours = @(Get-Process -Name "oldskul" -ErrorAction SilentlyContinue |
        Where-Object { $preExisting -notcontains $_.Id })
    if ($launcher -and -not $launcher.HasExited) { $ours += $launcher }
    $ours | Sort-Object Id -Unique | Stop-Process -Force -ErrorAction SilentlyContinue
}

function Remove-SmokeScratch {
    # The scratch settings folder the smoke test used, and the
    # environment that pointed at it. Both are this run's own.
    #
    # The folder holds the log the app was writing, and Windows keeps
    # a file locked for a moment after the process that had it open is
    # stopped - so the first attempt often fails, and the folder is
    # left behind in the temp directory. Try a few times before
    # giving up on it.
    for ($attempt = 0; $attempt -lt 10; $attempt++) {
        if (-not (Test-Path $smokeConfig)) { break }
        Remove-Item -Recurse -Force $smokeConfig -ErrorAction SilentlyContinue
        if (-not (Test-Path $smokeConfig)) { break }
        Start-Sleep -Milliseconds 300
    }
    Remove-Item Env:\OLDSKUL_CONFIG_DIR -ErrorAction SilentlyContinue
    Remove-Item Env:\OLDSKUL_INSTANCE_SCOPE -ErrorAction SilentlyContinue
}

if (-not $window) {
    Write-Host ""
    if ($crash) {
        Write-Host ("FAIL: the app crashed during startup - error dialog '" + $crash.MainWindowTitle + "' (pid " + $crash.Id + ").") -ForegroundColor Red
        Write-Host "      The dialog holds the traceback. It is being closed now - re-run to read it, or build with console=True."
    } elseif ($died) {
        Write-Host "FAIL: the process exited during startup without ever showing a window." -ForegroundColor Red
    } else {
        Write-Host "FAIL: no main window appeared within $TimeoutSec seconds." -ForegroundColor Red
        Get-Process -Name "oldskul" -ErrorAction SilentlyContinue |
            Where-Object { $preExisting -notcontains $_.Id } |
            ForEach-Object { Write-Host ("  pid=" + $_.Id + " title='" + $_.MainWindowTitle + "'") }
    }
    Stop-OldSkulProcesses
    Remove-SmokeScratch
    exit 1
}

Start-Sleep -Milliseconds 800

if (-not $window.Responding) {
    Write-Host ""
    Write-Host "FAIL: the application window is not responding." -ForegroundColor Red
    Stop-OldSkulProcesses
    Remove-SmokeScratch
    exit 1
}

Write-Host ""
Write-Host ("OK: window '" + $window.MainWindowTitle + "' (pid " + $window.Id + ") is up and responding.") -ForegroundColor Green

Stop-OldSkulProcesses
Remove-SmokeScratch
exit 0
