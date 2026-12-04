; Inno Setup Script for MailLingerK
; Dành cho trường hợp muốn tạo file cài đặt MailLingerK-Setup.exe

#define MyAppName "MailLingerK"
#define MyAppVersion "0.1.1"
#define MyAppPublisher "KHANGVLP Team"
#define MyAppExeName "MailLingerK.exe"

[Setup]
AppId={{9F57BA40-4A92-4C9F-9E02-8610EF60DE99}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\MailLingerK
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=MailLingerK-Setup
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "startupicon"; Description: "Tự động chạy khi khởi động máy tính Windows"; GroupDescription: "Tự động chạy:"; Flags: unchecked

[Files]
Source: "dist\MailLingerK.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "config.example.yaml"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
; NOTE: Do not use "Flags: ignoreversion" on any shared system files

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon
Name: "{userstartup}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: startupicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent
