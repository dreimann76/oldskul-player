<#
.SYNOPSIS
    Build a standalone OldSkul Player executable via PyInstaller.

.DESCRIPTION
    Phase 5 packaging. Produces dist/oldskul.exe.

    The spec lives at the project root (oldskul.spec) and bundles the
    whole Python environment + theme assets into a single .exe.

.EXAMPLE
    .\scripts\build.ps1

.NOTES
    First-run prerequisite: PyInstaller must be installed in the
    project's .venv. This script will install it automatically if
    missing.
#>
[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = Resolve-Path (Join-Path $ScriptDir "..")
Set-Location $ProjectRoot

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$VenvPyInstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"


function Invoke-Native {
    <#
    .SYNOPSIS
        Run a native command and report its exit code.

    .DESCRIPTION
        A native command's stderr becomes an error record in PowerShell
        when its output is piped, and $ErrorActionPreference = "Stop"
        then treats the very first line as fatal. pip and PyInstaller
        both write ordinary progress to stderr, so a build would die on
        its first line of output - and it would die only when the
        caller happened to redirect the script's stderr, which makes it
        a maddening bug to reproduce.

        So the preference is relaxed for the call and the exit code is
        returned instead. What the caller actually wants to know is
        whether the command worked, not whether it printed anything on
        the wrong stream.

    .PARAMETER FilePath
        The program to run.

    .PARAMETER CommandArguments
        The arguments, as an array. Pass them as an array rather than
        loose, so that anything beginning with a dash is not mistaken
        for a parameter of this function.

    .OUTPUTS
        The command's exit code.
    #>
    param(
        [Parameter(Mandatory = $true)]
        [string]$FilePath,
        [Parameter(Mandatory = $true)]
        [string[]]$CommandArguments
    )

    $PreviousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $FilePath @CommandArguments | Out-Host
        return $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $PreviousErrorAction
    }
}

if (-not (Test-Path $VenvPython)) {
    throw "Virtual environment not found. Run .\scripts\setup.ps1 first."
}

# Make sure the package is installed in editable mode so the bundle
# can import oldskul.* modules reliably.
#
# The Windows media extras go with it: the frozen build should carry
# the media session, and the versions have to be the ones this build
# was tested against, so they are pinned here rather than left to
# whatever happens to be installed.  The packages are Windows-only and
# entirely optional - without them the player simply does not join
# the media controls.
Write-Host "Verifying editable install of oldskul..." -ForegroundColor Cyan
$ExitCode = Invoke-Native -FilePath $VenvPython -CommandArguments @(
    "-m", "pip", "install", "-e", ".[windows-media]"
)
if ($ExitCode -ne 0) {
    throw "Could not install the package in editable mode (pip exited with code $ExitCode)."
}

# Say what the media extras actually are, so that a build's contents
# can be written down rather than guessed at.
Write-Host "Windows media packages:" -ForegroundColor Cyan
$ExitCode = Invoke-Native -FilePath $VenvPython -CommandArguments @(
    "-m", "pip", "list", "--format=freeze"
)
$MediaPackages = @(
    "winrt-runtime",
    "winrt-Windows.Foundation",
    "winrt-Windows.Foundation.Collections",
    "winrt-Windows.Media",
    "winrt-Windows.Media.Control",
    "winrt-Windows.Media.Playback",
    "winrt-Windows.Storage.Streams"
)
foreach ($Package in $MediaPackages) {
    $Found = & $VenvPython -m pip show $Package 2>$null | Select-String "^Version:"
    if ($Found) {
        Write-Host ("  " + $Package + " " + ($Found -replace "^Version:\s*", ""))
    } else {
        Write-Host ("  " + $Package + " (not installed)")
    }
}

# Make sure PyInstaller is present; install if not.
if (-not (Test-Path $VenvPyInstaller)) {
    Write-Host "PyInstaller not found in .venv; installing..." -ForegroundColor Yellow
    $ExitCode = Invoke-Native -FilePath $VenvPython -CommandArguments @(
        "-m", "pip", "install", "pyinstaller>=6.0"
    )
    if ($ExitCode -ne 0) {
        throw "Could not install PyInstaller (pip exited with code $ExitCode)."
    }
}

# PySide6 hooks are available (PyInstaller ships them, but they
# require PySide6 to be importable).
Write-Host "Verifying PySide6 import..." -ForegroundColor Cyan
$ExitCode = Invoke-Native -FilePath $VenvPython -CommandArguments @(
    "-c", "import PySide6; print('PySide6', PySide6.__version__)"
)
if ($ExitCode -ne 0) {
    throw "PySide6 is not importable in the project's virtual environment."
}

# Build.
Write-Host ""
Write-Host "Building OldSkul Player executable..." -ForegroundColor Cyan

$OutputExe = Join-Path $ProjectRoot "dist\oldskul.exe"

# PyInstaller's --noconfirm empties the folder it writes to before it
# starts, which would take anything else that is sitting in dist/ with
# it. The build therefore goes to a scratch folder, and only the
# executable is moved across.
$ScratchDist = Join-Path $ProjectRoot "build\dist"

# The artwork is frozen.  The relic's runes - the jaw's seven letters
# and the crown's Dagaz - are baked into the PNG that ships, and a
# routine build packages that PNG as it stands: it never rebuilds it,
# and it never touches it.  The hash is taken before and after the
# build so that this is checked rather than assumed.
$Artwork = Join-Path $ProjectRoot "src\oldskul\skull\assets\skull_relic\skull_base.png"
$ArtworkHashBefore = if (Test-Path $Artwork) {
    (Get-FileHash -Path $Artwork -Algorithm SHA256).Hash
} else {
    $null
}

# Remove the previous build first. Two reasons: a stale exe must never be
# left behind masquerading as a fresh one, and a running instance holds a
# lock on the file that PyInstaller cannot overwrite.
if (Test-Path $OutputExe) {
    try {
        Remove-Item -Path $OutputExe -Force -ErrorAction Stop
    } catch {
        throw ("Could not remove the previous build - it is probably still running. " +
               "Close it and re-run. (" + $_.Exception.Message + ")")
    }
}

$BuildExitCode = Invoke-Native -FilePath $VenvPyInstaller -CommandArguments @(
    "--noconfirm", "--clean",
    "--distpath", $ScratchDist,
    "oldskul.spec"
)

if ($BuildExitCode -ne 0) {
    Write-Host ""
    Write-Host "Build failed - PyInstaller exited with code $BuildExitCode. See the output above." -ForegroundColor Red
    exit 1
}

# The artwork must be exactly as it was before the build.
if ($null -ne $ArtworkHashBefore) {
    $ArtworkHashAfter = (Get-FileHash -Path $Artwork -Algorithm SHA256).Hash
    if ($ArtworkHashAfter -ne $ArtworkHashBefore) {
        Write-Host ""
        Write-Host "The artwork changed during the build - it must not." -ForegroundColor Red
        Write-Host ("  before: " + $ArtworkHashBefore) -ForegroundColor Red
        Write-Host ("  after:  " + $ArtworkHashAfter) -ForegroundColor Red
        exit 1
    }
    Write-Host "The artwork is unchanged: $ArtworkHashAfter" -ForegroundColor Cyan
}

$BuiltExe = Join-Path $ScratchDist "oldskul.exe"

if (Test-Path $BuiltExe) {
    # Only the executable is moved across, so that anything else in
    # dist/ is left where it was.
    Copy-Item $BuiltExe $OutputExe -Force
    Remove-Item -Path $ScratchDist -Recurse -Force -ErrorAction SilentlyContinue
    $SizeMB = [math]::Round((Get-Item $OutputExe).Length / 1MB, 1)
    Write-Host ""
    Write-Host "Build complete: $OutputExe ($SizeMB MB)" -ForegroundColor Green
    Write-Host ""
    Write-Host "Run it:  &$OutputExe" -ForegroundColor Cyan
} else {
    Write-Host ""
    Write-Host "Build failed - check the output above for errors." -ForegroundColor Red
    exit 1
}
