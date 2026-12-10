<#
.SYNOPSIS
    Build the OldSkul Player release folder.

.DESCRIPTION
    Makes release\OldSkul-v<version>-win64\ - the verified folder the
    installer packages and the portable ZIP is made from.

    The build is a **folder** and not a single file, and that is
    deliberate: the LGPL libraries the player runs on have to be
    ordinary files that the person using it can replace, and a
    single-file build unpacks them into a temporary folder at every
    launch and throws the folder away.

    The artwork is frozen.  The relic's runes are baked into the PNG
    that ships, and a routine build packages that PNG as it stands:
    it never rebuilds it and never touches it.  The hash is taken
    before and after the build, so that is checked rather than
    assumed.

    The development executable in dist\ is not touched.

.EXAMPLE
    .\scripts\build_the_release.ps1

.EXAMPLE
    .\scripts\build_the_release.ps1 -Version 1.0.0
#>
[CmdletBinding()]
param(
    [string]$Version = "1.0.0",

    # Where the release folder is staged.
    [string]$OutputDir = ""
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $ScriptDir "..")).ProviderPath

if (-not $OutputDir) {
    $OutputDir = Join-Path $ProjectRoot ("release\OldSkul-v" + $Version + "-win64")
}
$OutputDir = $OutputDir.TrimEnd("\")
$Scratch = Join-Path $ProjectRoot "build\release-dist"
$Work = Join-Path $ProjectRoot "build\release-work"

Write-Host "OldSkul Player release folder" -ForegroundColor Cyan
Write-Host ("  version : " + $Version)
Write-Host ("  output  : " + $OutputDir)
Write-Host ""

# ---- The artwork is frozen -------------------------------------------------

$Artwork = Join-Path $ProjectRoot "src\oldskul\skull\assets\skull_relic\skull_base.png"
$ArtworkHashBefore = (Get-FileHash -Path $Artwork -Algorithm SHA256).Hash
Write-Host ("  the artwork: " + $ArtworkHashBefore)

# ---- The build -------------------------------------------------------------

Write-Host ""
Write-Host "1. building" -ForegroundColor Yellow

if (Test-Path $Scratch) { Remove-Item -Recurse -Force $Scratch }
if (Test-Path $Work) { Remove-Item -Recurse -Force $Work }

$env:OLDSKUL_ONEDIR = "1"
$pyinstaller = Join-Path $ProjectRoot ".venv\Scripts\pyinstaller.exe"
if (-not (Test-Path $pyinstaller)) {
    throw "PyInstaller is not in the virtual environment.  Run .\scripts\setup.ps1 first."
}

# A native command's output on the error stream would otherwise be
# raised as a terminating error, and PyInstaller writes its progress
# there.  The exit code is what decides whether the build worked.
$previous = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $pyinstaller --noconfirm --clean --distpath $Scratch --workpath $Work oldskul.spec
$code = $LASTEXITCODE
$ErrorActionPreference = $previous
if ($code -ne 0) { throw "PyInstaller exited with code $code." }

$Built = Join-Path $Scratch "oldskul"
if (-not (Test-Path (Join-Path $Built "oldskul.exe"))) {
    throw "The build did not produce oldskul.exe."
}
if (-not (Test-Path (Join-Path $Built "_internal"))) {
    throw "The build did not produce the _internal folder."
}

$ArtworkHashAfter = (Get-FileHash -Path $Artwork -Algorithm SHA256).Hash
if ($ArtworkHashAfter -ne $ArtworkHashBefore) {
    throw ("The artwork changed during the build - it must not.  " +
           $ArtworkHashBefore + " -> " + $ArtworkHashAfter)
}
Write-Host "  the artwork is unchanged."

# ---- Staging ---------------------------------------------------------------

Write-Host ""
Write-Host "2. staging" -ForegroundColor Yellow

if (Test-Path $OutputDir) { Remove-Item -Recurse -Force $OutputDir }
New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null

# The *contents* of the build folder, not the folder itself: the
# executable and the _internal folder belong at the top of the
# release, side by side.
Copy-Item -Path (Join-Path $Built "*") -Destination $OutputDir -Recurse -Force

# The documents that travel with the application.
#
# The guide here is the **portable** one - it says "unzip this folder
# and run it" - and it is not the guide the installer installs, which
# says where the player went and how to remove it.  The two are
# different documents for two different situations, and a portable
# copy that says "the player is in %LOCALAPPDATA%" would be wrong.
$documents = @{
    "LICENSE"                            = "LICENSE.txt"
    "THIRD-PARTY-NOTICES.md"             = "THIRD-PARTY-NOTICES.txt"
    "docs\release-notes-1.0.0.md"        = "RELEASE-NOTES.txt"
    "scripts\release\README.txt"        = "README.txt"
}
foreach ($source in $documents.Keys) {
    $from = Join-Path $ProjectRoot $source
    if (-not (Test-Path $from)) { throw ("The document is not there: " + $from) }
    Copy-Item -Path $from -Destination (Join-Path $OutputDir $documents[$source]) -Force
}

# The licence texts.  The LGPL says the work must be accompanied by a
# copy of the GNU GPL and of the LGPL itself, so they travel with the
# program and not only with the notices.
$licences = Join-Path $ProjectRoot "licences"
if (-not (Test-Path $licences)) { throw "The licences folder is not there: $licences" }
Copy-Item -Path $licences -Destination $OutputDir -Recurse -Force
Write-Host ("  " + (Get-ChildItem $OutputDir -File).Count + " documents and the application.")

# ---- The checksums and the archive -----------------------------------------

Write-Host ""
Write-Host "3. the checksums and the archive" -ForegroundColor Yellow

$python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$previous = $ErrorActionPreference
$ErrorActionPreference = "Continue"
& $python (Join-Path $ScriptDir "make_the_release.py") $OutputDir
$code = $LASTEXITCODE
$ErrorActionPreference = $previous
if ($code -ne 0) { throw "make_the_release.py exited with code $code." }

# ---- The summary -----------------------------------------------------------

Write-Host ""
Write-Host "4. the summary" -ForegroundColor Yellow
$files = Get-ChildItem $OutputDir -Recurse -File
$bytes = ($files | Measure-Object Length -Sum).Sum
$archive = "$OutputDir.zip"
Write-Host ("  the folder : " + $OutputDir)
Write-Host ("  " + $files.Count + " files, " + ("{0:N0}" -f $bytes) + " bytes")
Write-Host ("  the archive: " + $archive)
if (Test-Path $archive) {
    Write-Host ("  " + ("{0:N0}" -f (Get-Item $archive).Length) + " bytes")
    Write-Host ("  sha256     : " + (Get-FileHash -Path $archive -Algorithm SHA256).Hash.ToLower())
}
Write-Host "  dist\ was not touched."
