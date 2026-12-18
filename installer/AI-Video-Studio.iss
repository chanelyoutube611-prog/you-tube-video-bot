; ============================================================================
; AI Video Studio — Inno Setup 6 Windows Installer Script
; Produces: AI-Video-Studio-Setup.exe
;
; Guarantees:
; - Installs application code, frontend/dist, docs & scripts to C:\Program Files\AI Video Studio
;   by default (user-customizable).
; - Keeps all private data, SQLite DBs, media, OAuth tokens & caches outside {app} in DATA_ROOT.
; - Never overwrites existing .env files, OAuth credentials, or SQLite databases on upgrade.
; - Preserves all private user data in DATA_ROOT during upgrades and uninstallation.
; - Detects/installs prerequisites via WinGet (admin approval prompted if needed for Program Files / WinGet).
; ============================================================================

#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif
#ifndef StageDir
  #define StageDir "..\dist-installer\stage"
#endif
#ifndef OutputDir
  #define OutputDir "..\dist-installer"
#endif

[Setup]
AppId={{8D6B4F2C-9E3A-4C17-B5F1-92C0A4E7D311}
AppName=AI Video Studio
AppVersion={#AppVersion}
AppVerName=AI Video Studio v{#AppVersion}
AppPublisher=AI Video Studio (Open Source / Local-First)
AppPublisherURL=https://github.com/chanelyoutube611-prog/you-tube-video-bot
AppSupportURL=https://github.com/chanelyoutube611-prog/you-tube-video-bot/issues
DefaultDirName={autopf}\AI Video Studio
DisableDirPage=no
DefaultGroupName=AI Video Studio
AllowNoIcons=yes
LicenseFile={#StageDir}\SECURITY.md
OutputDir={#OutputDir}
OutputBaseFilename=AI-Video-Studio-Setup
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
UninstallDisplayName=AI Video Studio v{#AppVersion}
SetupLogging=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "installdeps"; Description: "Auto-install missing prerequisites via WinGet (Python 3.12, Node.js LTS, Git, FFmpeg)"; GroupDescription: "Runtime Environment:"

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI Video Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\scripts\launch-studio.ps1"" -AppRoot ""{app}"" -DataRoot ""{code:GetDataRoot}"""; WorkingDir: "{code:GetDataRoot}"; Comment: "Launch AI Video Studio (Production Mode)"
Name: "{group}\AI Video Studio Environment Doctor"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -NoExit -File ""{app}\scripts\doctor.ps1"" -RepoRoot ""{app}"" -DataRoot ""{code:GetDataRoot}"""; WorkingDir: "{code:GetDataRoot}"
Name: "{group}\Uninstall AI Video Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\AI Video Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""{app}\scripts\launch-studio.ps1"" -AppRoot ""{app}"" -DataRoot ""{code:GetDataRoot}"""; WorkingDir: "{code:GetDataRoot}"; Tasks: desktopicon; Comment: "Launch AI Video Studio (Production Mode)"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\.venv"
Type: filesandordirs; Name: "{app}\frontend\node_modules"
Type: files; Name: "{app}\start-studio.cmd"

[Code]
var
  DataRootPage: TInputDirWizardPage;
  SkipSetupRun: Boolean;

function DefaultDataRootDir(): String;
begin
  if DirExists('D:\') then
    Result := 'D:\ai-video-studio-data'
  else
    Result := ExpandConstant('{localappdata}\AI Video Studio Data');
end;

procedure InitializeWizard();
var
  CmdDataRoot: String;
begin
  SkipSetupRun := ExpandConstant('{param:SKIPSETUP|0}') = '1';

  DataRootPage := CreateInputDirPage(
    wpSelectDir,
    'Private Data & Media Directory',
    'Where should AI Video Studio store private recordings, SQLite databases, OAuth tokens, renders, and AI models?',
    'All private user data is stored OUTSIDE the application directory so upgrades and uninstallations never delete your work.'#13#10 +
    'Existing .env files, OAuth credentials, and SQLite databases are always preserved.',
    False,
    ''
  );
  DataRootPage.Add('Private Data Directory (DATA_ROOT):');

  CmdDataRoot := ExpandConstant('{param:DATAROOT|}');
  if CmdDataRoot <> '' then
    DataRootPage.Values[0] := CmdDataRoot
  else
    DataRootPage.Values[0] := DefaultDataRootDir();
end;

function GetDataRoot(Param: String): String;
begin
  if DataRootPage <> nil then
    Result := DataRootPage.Values[0]
  else
    Result := DefaultDataRootDir();
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Args: String;
  ResultCode: Integer;
  DataRootVal: String;
  SkipPkgFlag: String;
begin
  if (CurStep = ssPostInstall) and (not SkipSetupRun) then
  begin
    DataRootVal := GetDataRoot('');
    ForceDirectories(DataRootVal);

    if ExpandConstant('{param:SKIPPKG|0}') = '1' then
      SkipPkgFlag := ' -SkipPackageInstall'
    else
      SkipPkgFlag := '';

    Args := '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\scripts\install.ps1') + '"' +
            ' -RepoRoot "' + ExpandConstant('{app}') + '"' +
            ' -DataRoot "' + DataRootVal + '"' +
            SkipPkgFlag;

    if WizardIsTaskSelected('installdeps') and (ExpandConstant('{param:SKIPDEPS|0}') <> '1') then
      Args := Args + ' -AutoInstallDeps';

    if not Exec('powershell.exe', Args, ExpandConstant('{app}'), SW_SHOW, ewWaitUntilTerminated, ResultCode) then
    begin
      MsgBox(
        'AI Video Studio copied files to "' + ExpandConstant('{app}') + '", but could not launch PowerShell setup.'#13#10 +
        'Run manually as Administrator or standard user:'#13#10 +
        'powershell -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\scripts\install.ps1') + '"',
        mbError, MB_OK
      );
    end
    else if ResultCode <> 0 then
    begin
      MsgBox(
        'AI Video Studio runtime setup exited with code ' + IntToStr(ResultCode) + '.'#13#10 +
        'If prerequisites (Python 3.12, Node.js LTS, Git, FFmpeg) require Administrator approval, re-run Setup as Administrator or run:'#13#10 +
        'powershell -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\scripts\doctor.ps1') + '"',
        mbError, MB_OK
      );
    end;
  end;
end;
