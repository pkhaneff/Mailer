; Inno Setup Script for Outlook PDF Watcher
; Dành cho trường hợp muốn tạo file cài đặt OutlookPDFWatcher-Setup.exe

#define MyAppName "Outlook PDF Watcher"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "KHANGVLP Team"
#define MyAppExeName "OutlookPDFWatcher.exe"

[Setup]
AppId={{9F57BA40-4A92-4C9F-9E02-8610EF60DE99}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\OutlookPDFWatcher
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=OutlookPDFWatcher-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon"; Description: "Tự động chạy khi khởi động máy tính Windows"; GroupDescription: "Tự động chạy:"; Flags: unchecked

[Files]
Source: "dist\OutlookPDFWatcher\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
; NOTE: Do not use "Flags: ignoreversion" on any shared system files

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
