; Inno Setup 6 script for the VoiceType installer.
; packaging\windows\build.bat compiles it after PyInstaller has built
; release\windows\VoiceType\. To compile it by hand:
;   ISCC /DAppVersion=0.1.0 /DRootDir=<project folder> /DOutputDir=<folder> VoiceType.iss

#ifndef AppVersion
  #define AppVersion "0.1.0"
#endif
#ifndef RootDir
  #define RootDir AddBackslash(SourcePath) + "..\.."
#endif
#ifndef OutputDir
  #define OutputDir RootDir + "\release\windows"
#endif
#define AppName "VoiceType"
#define AppExe "VoiceType.exe"

[Setup]
; AppId identifies the app for upgrades and uninstall: never change it.
AppId={{8F3C2A51-6B7E-4D2C-9A1F-5E4B3C2D1A90}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppName}
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; Installs for the current user without admin rights by default; the user can
; choose "all users" in a dialog (that needs admin rights).
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename={#AppName}-{#AppVersion}-Setup
SetupIconFile={#RootDir}\src\voice_type\assets\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Asks to close a running VoiceType before files are replaced.
CloseApplications=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
#if FileExists(AddBackslash(CompilerPath) + "Languages\Vietnamese.isl")
Name: "vietnamese"; MessagesFile: "compiler:Languages\Vietnamese.isl"
#endif

[CustomMessages]
english.StartWithWindows=Start {#AppName} when I sign in to Windows
english.OtherTasks=Other options:
#if FileExists(AddBackslash(CompilerPath) + "Languages\Vietnamese.isl")
vietnamese.StartWithWindows=Tự chạy {#AppName} khi đăng nhập Windows
vietnamese.OtherTasks=Tùy chọn khác:
#endif

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startup"; Description: "{cm:StartWithWindows}"; GroupDescription: "{cm:OtherTasks}"; Flags: unchecked

[InstallDelete]
; Remove files of the previous version so no stale libraries are left behind.
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#RootDir}\release\windows\VoiceType\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon
Name: "{userstartup}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: startup

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

; Downloaded models and settings live in %LOCALAPPDATA%\VoiceType and are kept
; on uninstall, so reinstalling does not download the models again.
