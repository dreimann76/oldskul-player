; OldSkul Player - the Windows installer.
;
; This packages the release candidate that has already been verified:
; the folder built by PyInstaller in its "onedir" shape, with the
; executable and the libraries it runs on side by side.  The installer
; copies that folder; it does not rebuild it, and it does not change
; the player.
;
; Build it with scripts\build_the_installer.ps1, which finds the Inno
; Setup compiler, checks the release folder, compiles the installer
; and writes the checksums.
;
; Two things are deliberate here, and both matter:
;
; * **The LGPL libraries stay ordinary files.**  They are copied to
;   {app}\_internal\PySide6 and {app}\_internal\shiboken6 as separate
;   files, and nothing is packed into the executable.  That is what
;   lets a person replace them, which is the right the LGPL gives
;   them - and THIRD-PARTY-NOTICES.txt, which is installed beside
;   them, says how.
;
; * **The installer never stops the player.**  A player the user is
;   using is theirs to close.  If OldSkul is running when the
;   installer starts, the installer says so and asks; it does not
;   terminate it, and it does not ask Windows to terminate it on its
;   behalf either.  CloseApplications is therefore off: the Restart
;   Manager would close the application for the user, and that is a
;   little too much like the thing we do not want to do.

; Every one of these may be given to the compiler on the command line
; with /D, which defines the symbol *publicly* - so it cannot be
; defined again here.  The guards below are what make that safe: the
; command line wins, and the value here is the fallback.
#ifndef MyAppName
  #define MyAppName "OldSkul"
#endif
#ifndef MyAppNameFull
  #define MyAppNameFull "OldSkul Player"
#endif
#ifndef MyAppPublisher
  #define MyAppPublisher "Dave"
#endif
#ifndef MyAppVersion
  #define MyAppVersion "1.0.0"
#endif
#ifndef MyAppExeName
  #define MyAppExeName "oldskul.exe"
#endif

; Where the verified release folder is, and where the installer is
; written.  Both are given by the build script; the defaults here are
; for building by hand from this directory.
;
; A trailing backslash is not wanted in either: Inno would read
; "...\\*" as an escaped backslash rather than a path.
#ifndef ReleaseSourceDir
  #define ReleaseSourceDir "..\..\release\OldSkul-v1.0.0-win64"
#endif
#ifndef InstallerOutputDir
  #define InstallerOutputDir "..\..\release\installer"
#endif

[Setup]
AppId={{6B4A4D2C-8E5B-4F1A-9C3D-7E2F1A6B9D40}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppNameFull} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL=https://github.com/dreimann76/oldskul-player
AppSupportURL=https://github.com/dreimann76/oldskul-player/issues

; Per-user by default: {autopf} is %LOCALAPPDATA%\Programs for an
; ordinary installation, and the Program Files folder when the user
; asks for an all-users installation on the first page.
DefaultDirName={autopf}\OldSkul
DisableProgramGroupPage=yes

; No administrator rights are needed to install this.  The all-users
; choice is offered on the first page for the people who want it.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog

; The player is 64-bit only, and it runs on Windows 10 and later.
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

OutputDir={#InstallerOutputDir}
OutputBaseFilename=OldSkul-Setup-{#MyAppVersion}
SetupIconFile=..\..\src\oldskul\oldskul.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppNameFull}
; The installer's own version resource.  A Windows version resource
; holds numbers, so the "-rc1" of the release candidate is not in it:
; the wizard says "OldSkul Player 1.0.0-rc1", and the property sheet
; says 1.0.0.0, which is the release this candidate is for.
VersionInfoVersion=1.0.0.0
VersionInfoProductVersion=1.0.0.0
VersionInfoProductName={#MyAppNameFull}
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription={#MyAppNameFull} - a retro-inspired desktop music player
Compression=lzma2
WizardStyle=modern

; A log of what the installer did, next to the other build artefacts.
SetupLogging=yes

; The installer does not close anything by itself.  See the note at
; the top of this file.
CloseApplications=no
RestartApplications=no

; The licence is shown before the install.  It is the player's own
; MIT licence - a page, not a wall of text.
LicenseFile={#ReleaseSourceDir}\LICENSE.txt
; And after it, the two things a new user wants to know: where the
; player keeps its settings, and that uninstalling keeps them too.
InfoAfterFile=after-the-install.txt

[Files]
; The application itself: the executable and the folder of libraries
; it runs on, copied exactly as the release folder holds them.  The
; directory structure matters - the loader looks for the libraries by
; path - so recursesubdirs is not optional.
;
; Two files of the portable release are left out of it.  Its README.txt
; says "There is no installer", which is true of the portable folder
; and false of an installed one; the installer's own guide takes its
; place below.  And its SHA256SUMS.txt is a manifest of the portable
; folder - which lists the portable README.txt, and so would be wrong
; here.
Source: "{#ReleaseSourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "\README.txt,\SHA256SUMS.txt"

; The licence material, which the LGPL and the MIT licence both
; require to travel with the libraries.  They are named one by one as
; well as being in the folder above, so that they cannot be left out
; by accident.
Source: "{#ReleaseSourceDir}\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ReleaseSourceDir}\THIRD-PARTY-NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#ReleaseSourceDir}\RELEASE-NOTES.txt"; DestDir: "{app}"; Flags: ignoreversion

; The licence texts.  The LGPL says the work must be accompanied by a
; copy of the GNU GPL and of the LGPL itself, and the older LGPL says
; the same of its own text; so they travel with the program, not
; only with the notices.
Source: "{#ReleaseSourceDir}\licences\*"; DestDir: "{app}\licences"; Flags: ignoreversion

; The guide to the installed layout.
Source: "README.txt"; DestDir: "{app}"; Flags: ignoreversion

[Tasks]
; The desktop shortcut is offered, and not taken by default.
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Icons]
; The Start menu shortcut.  {autoprograms} is the Programs folder of
; the account the installer runs as, and the common one when the user
; has asked for an all-users installation.
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "{#MyAppNameFull} - a retro-inspired desktop music player"
; The desktop shortcut, if the user asked for it.
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; IconFilename: "{app}\{#MyAppExeName}"; Comment: "{#MyAppNameFull} - a retro-inspired desktop music player"; Tasks: desktopicon

[Run]
; The player is not started by itself.  This is a box the user can
; tick, and it is unticked by default.
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#MyAppNameFull}}"; Flags: nowait postinstall skipifsilent

[Code]

{ Is an OldSkul running?
  The player keeps one instance, so a second copy of it is not the
  thing the installer should be fighting with.  The installer only
  ever asks; it never stops anything.

  The check is made with tasklist and findstr: findstr says whether it
  found the line, and it says so in its exit code, so nothing has to
  be read out of a file. }
function PlayerIsRunning: Boolean;
var
  ResultCode: Integer;
begin
  Result := False;
  if Exec(ExpandConstant('{cmd}'),
    '/C tasklist /FI "IMAGENAME eq oldskul.exe" /NH | findstr /C:"oldskul.exe" > nul',
    '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    Result := (ResultCode = 0);
  end;
end;

{ Before anything is copied: is the source folder there, and is the
  player running?

  The first is a build mistake and is worth saying so plainly.  The
  second is the user's own player, and the only thing to be done
  about it is to ask. }
function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';

  if not FileExists(ExpandConstant('{#ReleaseSourceDir}\{#MyAppExeName}')) then
  begin
    Result := 'The release folder is not where the installer expects it.'
      + #13#10 + #13#10
      + 'Expected:' + #13#10
      + ExpandConstant('{#ReleaseSourceDir}') + #13#10 + #13#10
      + 'The installer cannot be built without it.  Build the release'
      + ' first, with scripts\build_the_release.ps1.';
    Exit;
  end;

  if PlayerIsRunning then
  begin
    if WizardSilent then
    begin
      { A silent install cannot ask, so it stops rather than guess. }
      Result := 'OldSkul is running.'
        + #13#10 + #13#10
        + 'Close OldSkul, then run the installer again.  Nothing was'
        + ' changed.';
    end
    else
    begin
      if MsgBox('OldSkul is running.' + #13#10 + #13#10
        + 'Please close it, and then choose OK to carry on with the'
        + ' installation.' + #13#10 + #13#10
        + 'Choose Cancel to stop the installation instead.',
        mbConfirmation, MB_OKCANCEL) = IDCANCEL then
      begin
        Result := 'The installation was stopped: OldSkul is still running.';
      end
      else if PlayerIsRunning then
      begin
        { They said OK, but it is still there. }
        Result := 'OldSkul is still running, so its files cannot be'
          + ' replaced.' + #13#10 + #13#10
          + 'Close OldSkul and run the installer again.  Nothing was'
          + ' changed.';
      end;
    end;
  end;
end;

{ After the files are in place: are the LGPL libraries where a person
  who wanted to replace them would look for them?

  They should be ordinary files under _internal, next to the
  executable.  If they are not, the right the LGPL gives away is not
  real, and the user should be told - because the notices installed
  beside them tell them they may replace those files. }
procedure CurStepChanged(CurStep: TSetupStep);
var
  Missing: String;
begin
  if CurStep <> ssPostInstall then
    Exit;

  Missing := '';
  if not FileExists(ExpandConstant('{app}\_internal\PySide6\Qt6Core.dll')) then
    Missing := Missing + '  ' + '_internal\PySide6\Qt6Core.dll' + #13#10;
  if not FileExists(ExpandConstant('{app}\_internal\PySide6\avcodec-63.dll')) then
    Missing := Missing + '  ' + '_internal\PySide6\avcodec-63.dll' + #13#10;
  if not FileExists(ExpandConstant('{app}\_internal\shiboken6\shiboken6.abi3.dll')) then
    Missing := Missing + '  ' + '_internal\shiboken6\shiboken6.abi3.dll' + #13#10;

  if Missing <> '' then
  begin
    { A silent install must not stop and wait for an answer, so the
      message is only put in front of a person who is there. }
    if not WizardSilent then
      MsgBox(
        'OldSkul is installed, but some of the libraries it runs on are'
        + ' not where they should be:' + #13#10 + #13#10 + Missing + #13#10
        + 'These are the LGPL libraries, and they are meant to be'
        + ' ordinary files that can be replaced.  Please report this.',
        mbError, MB_OK);
  end;
end;
