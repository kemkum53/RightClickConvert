; Inno Setup script for RightClickConvert 2.
; Build with:  python scripts\build.py --installer
; (expects the PyInstaller one-folder build in dist\RightClickConvert)

#ifndef AppVersion
  #define AppVersion "2.0.0"
#endif
#define AppName "RightClickConvert"
#define AppExe "RightClickConvert.exe"

[Setup]
AppId={{7C1E5F0A-6B2D-4F7E-9D3A-2C5B8E1F4A90}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=kemkum53
AppPublisherURL=https://github.com/kemkum53/RightClickConvert
AppSupportURL=https://github.com/kemkum53/RightClickConvert/issues
; Per-user install: no administrator rights, matches the per-user (HKCU) context menu.
PrivilegesRequired=lowest
DefaultDirName={autopf}\{#AppName}
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=..\dist
OutputBaseFilename=RightClickConvert-Setup-{#AppVersion}
SetupIconFile=..\src\rightclickconvert\resources\icon.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
ShowLanguageDialog=auto
VersionInfoVersion={#AppVersion}

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
tr.ShellMenu=Video ve ses dosyalarının sağ tık menüsüne “Dönüştür” ekle
en.ShellMenu=Add “Convert” to the right-click menu of video and audio files
tr.Integration=Windows entegrasyonu:
en.Integration=Windows integration:

[Tasks]
Name: "shellmenu"; Description: "{cm:ShellMenu}"; GroupDescription: "{cm:Integration}"
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\dist\RightClickConvert\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; Remove files of a previous version that the new build no longer ships.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
; Carry the language picked in the installer over to the app (also labels the menu).
Filename: "{app}\{#AppExe}"; Parameters: "--set-language {language}"; Flags: runhidden waituntilterminated
Filename: "{app}\{#AppExe}"; Parameters: "--install-shell"; Tasks: shellmenu; Flags: runhidden waituntilterminated
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#AppExe}"; Parameters: "--uninstall-shell"; Flags: runhidden waituntilterminated; RunOnceId: "RemoveShellMenu"

[UninstallDelete]
; ffmpeg downloaded by the app (~120 MB). User settings in %APPDATA% are kept.
Type: filesandordirs; Name: "{localappdata}\RightClickConvert\ffmpeg"
