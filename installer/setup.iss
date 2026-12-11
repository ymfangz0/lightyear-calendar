; 光年日历 安装包脚本（Inno Setup 6）
; 编译：ISCC.exe installer\setup.iss
; 安装范围：当前用户（免管理员权限），安装到 %LOCALAPPDATA%\Programs\光年日历

#define AppName "光年日历"
#define AppVersion "1.6.5"
#define AppPublisher "光年日历"
#define AppExeName "光年日历.exe"

[Setup]
AppId={{9C1E7B42-8F3A-4D51-A7C6-2E5B9D0F1A33}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
DefaultDirName={localappdata}\Programs\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist_installer
OutputBaseFilename=光年日历-安装程序-{#AppVersion}
SetupIconFile=..\build\app.ico
UninstallDisplayIcon={app}\{#AppExeName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
Source: "..\dist\光年日历\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExeName}"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExeName}"; Description: "立即运行 {#AppName}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; 仅清理安装目录内的残留文件；用户数据在 %APPDATA%\光年日历\桌面日历，卸载不删除
Type: filesandordirs; Name: "{app}\_internal\__pycache__"
