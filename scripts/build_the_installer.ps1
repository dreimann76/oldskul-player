<#
.SYNOPSIS
    Build the OldSkul Player Windows installer from the verified release.

.DESCRIPTION
    Compiles scripts\installer\oldskul.iss with the Inno Setup compiler.

    The installer is built from the release folder that has already been
    verified - the PyInstaller folder build - and the installer does not
    rebuild the application.  The folder is checked first: the files that
    have to be in it must be there, and the executable's own version
    resource must agree with the version the installer is going to claim.

    The compiler is found in the usual places, or with -IsccPath.

.EXAMPLE
    .\scripts\build_the_installer.ps1

.EXAMPLE
    .\scripts\build_the_installer.ps1 -Version 1.0.0
#>
[CmdletBinding()]
param(
    # The version the installer will claim.  It has to be the version the
    # application itself carries, or the installer would be lying about
    # what it installed.
    [string]$Version = "1.0.0",

    # The verified release folder to package.
    [string]$ReleaseFolder = "",

    # Where the installer is written.
    [string]$OutputDir = "",

    # The Inno Setup compiler, if it is somewhere unusual.
    [string]$IsccPath = "",

    # For the upgrade test only: build an installer whose own version
    # is not the version the application carries, so that the upgrade
    # path can be exercised without rebuilding the application.
    [switch]$AllowVersionMismatch
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ProjectRoot = (Resolve-Path -LiteralPath (Join-Path $ScriptDir "..")).ProviderPath

if (-not $ReleaseFolder) {
    $ReleaseFolder = Join-Path $ProjectRoot "release\OldSkul-v1.0.0-win64"
}
if (-not $OutputDir) {
    $OutputDir = Join-Path $ProjectRoot "release\installer"
}

# The resolved path is put in a variable of its own: $ReleaseFolder is a
# [string] parameter, and assigning a PathInfo to it would turn it into
# a string at once - which would leave nothing to ask for its path.
$resolved = Resolve-Path -LiteralPath $ReleaseFolder -ErrorAction SilentlyContinue
if (-not $resolved) {
    throw "The release folder is not there: $ReleaseFolder"
}
$ReleaseFolder = $resolved.ProviderPath

$ScriptDir = Join-Path $ProjectRoot "scripts\installer"
$IssFile = Join-Path $ScriptDir "oldskul.iss"

Write-Host "OldSkul Player installer" -ForegroundColor Cyan
Write-Host ("  version : " + $Version)
Write-Host ("  source  : " + $ReleaseFolder)
Write-Host ("  output  : " + $OutputDir)
Write-Host ""

# ---- 1. The source release folder ------------------------------------------

Write-Host "1. the release folder" -ForegroundColor Yellow

$exe = Join-Path $ReleaseFolder "oldskul.exe"
$internal = Join-Path $ReleaseFolder "_internal"

if (-not (Test-Path $exe)) { throw "The release folder has no oldskul.exe." }
if (-not (Test-Path $internal)) { throw "The release folder has no _internal folder." }

foreach ($document in @("LICENSE.txt", "THIRD-PARTY-NOTICES.txt", "RELEASE-NOTES.txt")) {
    $path = Join-Path $ReleaseFolder $document
    if (-not (Test-Path $path)) { throw ("The release folder has no " + $document + ".") }
}

# The version the executable carries has to be the version the installer
# claims.  An installer that says 1.0.0 and installs 1.0.0-rc1 is worse
# than no installer at all.
$info = (Get-Item $exe).VersionInfo
if ($info.ProductVersion -ne $Version) {
    if ($AllowVersionMismatch) {
        Write-Host ("  WARNING: the executable says '" + $info.ProductVersion +
            "' but the installer will say '" + $Version + "'.") -ForegroundColor Yellow
        Write-Host "  This is only for the upgrade test." -ForegroundColor Yellow
    }
    else {
        throw ("The executable says version '" + $info.ProductVersion +
               "' but the installer was asked for '" + $Version + "'.")
    }
}
if ($info.ProductName -ne "OldSkul Player") {
    throw ("The executable's product name is '" + $info.ProductName + "'.")
}
Write-Host ("  the executable says: " + $info.ProductName + " " + $info.ProductVersion)

# The LGPL libraries have to be ordinary files in the folder, or the
# right to replace them is not there to be exercised.
foreach ($dll in @("PySide6\Qt6Core.dll", "PySide6\avcodec-63.dll", "shiboken6\shiboken6.abi3.dll")) {
    $path = Join-Path $internal $dll
    if (-not (Test-Path $path)) { throw ("The release folder has no _internal\" + $dll + ".") }
}
Write-Host ("  the LGPL libraries are ordinary files in _internal.")

# The checksums of the folder, if it has them, must still hold.
$sums = Join-Path $ReleaseFolder "SHA256SUMS.txt"
if (Test-Path $sums) {
    $bad = @()
    foreach ($line in (Get-Content $sums)) {
        if (-not $line.Trim()) { continue }
        $parts = $line -split '\s+', 2
        $path = Join-Path $ReleaseFolder $parts[1].Trim()
        if (-not (Test-Path $path)) { $bad += $parts[1].Trim(); continue }
        $actual = (Get-FileHash -Path $path -Algorithm SHA256).Hash.ToLower()
        if ($actual -ne $parts[0].ToLower()) { $bad += $parts[1].Trim() }
    }
    if ($bad.Count -gt 0) {
        throw ("The release folder does not match its own checksums: " + ($bad -join ", "))
    }
    Write-Host "  the folder matches its own SHA256SUMS.txt."
}

$fileCount = (Get-ChildItem $ReleaseFolder -Recurse -File).Count
$byteCount = (Get-ChildItem $ReleaseFolder -Recurse -File | Measure-Object Length -Sum).Sum
Write-Host ("  " + $fileCount + " files, " + ("{0:N0}" -f $byteCount) + " bytes")
Write-Host ""

# ---- 2. The compiler -------------------------------------------------------

Write-Host "2. the Inno Setup compiler" -ForegroundColor Yellow

function Find-Iscc {
    param([string]$Given)

    if ($Given) {
        if (Test-Path $Given) { return (Resolve-Path $Given).Path }
        throw "The compiler is not there: $Given"
    }

    $onPath = Get-Command "ISCC.exe" -ErrorAction SilentlyContinue
    if ($onPath) { return $onPath.Source }

    $candidates = @()
    foreach ($root in @(${env:ProgramFiles(x86)}, $env:ProgramFiles,
                        "$env:LOCALAPPDATA\Programs")) {
        if (-not $root) { continue }
        foreach ($version in @("Inno Setup 6", "Inno Setup 5")) {
            $candidates += (Join-Path $root (Join-Path $version "ISCC.exe"))
        }
    }
    foreach ($candidate in $candidates) {
        if (Test-Path -LiteralPath $candidate) { return $candidate }
    }
    throw ("Inno Setup is not installed.  Install it from https://jrsoftware.org/isdl.php - " +
           "or with: winget install --id JRSoftware.InnoSetup --exact")
}

$iscc = Find-Iscc -Given $IsccPath
$isccVersion = (Get-Item $iscc).VersionInfo.ProductVersion
Write-Host ("  " + $iscc)
Write-Host ("  version " + $isccVersion)
Write-Host ""

# ---- 3. Compile ------------------------------------------------------------

Write-Host "3. compiling" -ForegroundColor Yellow

if (-not (Test-Path $OutputDir)) {
    New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
}

$expected = Join-Path $OutputDir ("OldSkul-Setup-" + $Version + ".exe")
if (Test-Path $expected) {
    Remove-Item -Force $expected
}

$log = Join-Path $OutputDir ("build-" + $Version + ".log")

# The source folder and the output folder are given to the script as
# defines, so that the .iss file does not have to know where they are.
# ISCC defines a symbol publicly, which means it cannot be defined
# again in the script - the .iss guards every one of these, so the
# command line wins.
$arguments = @(
    "/DReleaseSourceDir=$ReleaseFolder",
    "/DInstallerOutputDir=$OutputDir",
    "/DMyAppVersion=$Version",
    $IssFile
)

# The compiler writes to the standard output and the standard error,
# and a native command's error output would otherwise be raised as a
# terminating error - which would hide the compiler's own message.
$previous = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$output = & $iscc @arguments 2>&1
$code = $LASTEXITCODE
$ErrorActionPreference = $previous

$output | ForEach-Object { Write-Host $_ }
[System.IO.File]::WriteAllLines($log, @($output | ForEach-Object { "$_" }),
    (New-Object System.Text.UTF8Encoding($false)))

if ($code -ne 0) {
    Write-Host ""
    Write-Host "The compiler failed.  Its log is: " + $log -ForegroundColor Red
    throw "Inno Setup returned $code."
}

if (-not (Test-Path $expected)) {
    throw ("The compiler finished, but there is no " + $expected + ".")
}
Write-Host ("  " + $expected)
Write-Host ""

# ---- 4. The checksums ------------------------------------------------------

Write-Host "4. the checksums" -ForegroundColor Yellow

$digest = (Get-FileHash -Path $expected -Algorithm SHA256).Hash.ToLower()

# Every installer in the output folder is listed, so that the manifest
# stays true when another one is built beside it - the upgrade test
# builds a separately versioned installer, and it must not knock the
# release candidate's own entry out.
$lines = @()
foreach ($file in (Get-ChildItem -LiteralPath $OutputDir -Filter "*.exe" | Sort-Object Name)) {
    $fileDigest = (Get-FileHash -Path $file.FullName -Algorithm SHA256).Hash.ToLower()
    $lines += $fileDigest + "  " + $file.Name
}
$sumFile = Join-Path $OutputDir "SHA256SUMS.txt"
[System.IO.File]::WriteAllText($sumFile, ($lines -join "`n") + "`n",
    (New-Object System.Text.UTF8Encoding($false)))
foreach ($line in $lines) { Write-Host ("  " + $line) }
Write-Host ""

# ---- 5. The summary --------------------------------------------------------

Write-Host "5. the summary" -ForegroundColor Yellow
Write-Host ("  the installer : " + $expected)
Write-Host ("  size          : " + ("{0:N0}" -f (Get-Item $expected).Length) + " bytes")
Write-Host ("  sha256        : " + $digest)
Write-Host ("  built from    : the verified release folder, unchanged")
Write-Host ("  the player    : not rebuilt, and not changed")
Write-Host ("  the log       : " + $log)
