; Inno Setup script - compiled by build_setup.bat
#define AppName "Uniloader"
#define AppVersion "2.4.0"
#define AppExe "Uniloader.exe"

[Setup]
AppId={{8F6A3C1E-2B7D-4E59-9C1A-5D3E7B2F4A10}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
DefaultDirName={localappdata}\Programs\{#AppName}
DisableDirPage=no
UsePreviousAppDir=yes
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
UsedUserAreasWarning=no
OutputDir=Output
OutputBaseFilename=Uniloader-Setup
SetupIconFile=assets\Uniloader.ico
UninstallDisplayIcon={app}\{#AppExe}
Compression=lzma2/max
SolidCompression=yes
; ffmpeg.exe and ffprobe.exe are mostly the same data: a window bigger than one of them stores it once
LZMADictionarySize=131072
LZMAUseSeparateProcess=yes
WizardStyle=modern
CloseApplications=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"
Name: "autostart"; Description: "Start with Windows (in the tray)"; GroupDescription: "Options:"; Flags: unchecked

[Files]
Source: "dist\Uniloader\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{userprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Uniloader.App"
Name: "{userdesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; AppUserModelID: "Uniloader.App"; Tasks: desktopicon

[Registry]
; ytdl:// link handler for the Chrome button
Root: HKCU; Subkey: "Software\Classes\ytdl"; ValueType: string; ValueName: ""; ValueData: "URL:{#AppName}"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\ytdl"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\ytdl\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"",0"
Root: HKCU; Subkey: "Software\Classes\ytdl\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""
; start with Windows
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Uniloader"; ValueData: """{app}\{#AppExe}"" ""--tray"""; Tasks: autostart
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: none; ValueName: "Uniloader"; Flags: uninsdeletevalue dontcreatekey

[Run]
; Windows can store programs compressed: far less disk space, same speed
Filename: "{sys}\compact.exe"; Parameters: "/c /s:""{app}"" /i /q /exe:lzx *.exe *.dll *.pyd"; StatusMsg: "Saving disk space..."; Flags: runhidden
; the app updates itself with a silent install, then it has to come back
Filename: "{app}\{#AppExe}"; Flags: nowait; Check: WizardSilent
Filename: "{app}\{#AppExe}"; Description: "Open {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
