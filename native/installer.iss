#define AppVersion "0.2.5"
[Setup]
AppId={{3672B0EA-9B47-45E6-91B2-58AB8939B761}
AppName=VigilAI
AppVersion={#AppVersion}
AppPublisher=VigilAI
DefaultDirName={localappdata}\Programs\VigilAI-Native
DefaultGroupName=VigilAI
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.19041
OutputDir=..\releases
OutputBaseFilename=VigilAI-Setup-{#AppVersion}-x64
Compression=zip
SolidCompression=no
WizardStyle=modern
UninstallDisplayIcon={app}\VigilAI.Native.exe
CloseApplications=yes
RestartApplications=no
SetupLogging=yes
[Files]
Source: "..\dist\VigilAI-Native\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "Configure-Installation.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "AI-CONNECTIONS.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "Remove-InstalledTask.ps1"; DestDir: "{app}"; Flags: ignoreversion
[Icons]
Name: "{autodesktop}\VigilAI"; Filename: "{app}\VigilAI.Native.exe"; WorkingDir: "{app}"
Name: "{group}\VigilAI"; Filename: "{app}\VigilAI.Native.exe"; WorkingDir: "{app}"
Name: "{group}\Uninstall VigilAI"; Filename: "{uninstallexe}"
[Run]
Filename: "{app}\VigilAI.Native.exe"; Description: "Open VigilAI"; Flags: nowait postinstall skipifsilent
[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File ""{app}\Remove-InstalledTask.ps1"" -InstallRoot ""{app}"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveVigilAITask"
[Code]
var DataPage: TInputDirWizardPage;
procedure InitializeWizard;
begin
  DataPage := CreateInputDirPage(wpSelectDir, 'Case data location', 'Keep your records separate from the application.', 'Choose your existing VigilAI data folder to retain its library and cases, or a new folder for a fresh workspace. Uninstalling leaves this folder untouched.', False, '');
  DataPage.Add('Data directory:');
  DataPage.Values[0] := ExpandConstant('{param:DATADIR|'+GetPreviousData('DataDirectory',ExpandConstant('{localappdata}\VigilAI\data'))+'}');
end;
procedure RegisterPreviousData(PreviousDataKey: Integer);
begin
  SetPreviousData(PreviousDataKey, 'DataDirectory', DataPage.Values[0]);
end;
function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = DataPage.ID then
    if (CompareText(RemoveBackslashUnlessRoot(DataPage.Values[0]),RemoveBackslashUnlessRoot(WizardDirValue))=0) or (Pos(Lowercase(AddBackslash(WizardDirValue)),Lowercase(AddBackslash(DataPage.Values[0])))=1) then begin
      MsgBox('Keep the data folder outside the installed application folder.',mbError,MB_OK); Result := False;
    end;
end;
procedure CurStepChanged(CurStep: TSetupStep);
var Code: Integer; Args: String;
begin
  if CurStep=ssPostInstall then begin
    Args := '-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "'+ExpandConstant('{app}\Configure-Installation.ps1')+'" -InstallRoot "'+ExpandConstant('{app}')+'" -DataDirectory "'+DataPage.Values[0]+'"';
    if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),Args,'',SW_HIDE,ewWaitUntilTerminated,Code) or (Code<>0) then
      RaiseException('Files installed, but data configuration or daily task setup failed. See the setup log and run Configure-Installation.ps1 to repair before launch.');
  end;
end;
