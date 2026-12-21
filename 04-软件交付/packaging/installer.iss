; ---------------------------------------------------------------
; 南宁市 PM2.5 未来 3 小时预测系统 —— Inno Setup 安装脚本
; 编译（任意目录执行）：
;   "C:\Users\Administrator\AppData\Local\Programs\Inno Setup 6\ISCC.exe" packaging\installer.iss
; 产物：04-软件交付/packaging/dist_installer/PM25Forecast_Setup_v1.0.0.exe
; 要求覆盖：向导可选择安装路径（默认页保留）、可选创建桌面快捷方式、
;           安装包体积 < 100MB（lzma2 压缩）、卸载入口与程序组。
; ---------------------------------------------------------------

#define AppName "南宁市 PM2.5 未来 3 小时预测系统"
#define AppShort "PM25Forecast"
#define AppVer "1.0.0"
#define AppPub "南宁市 PM2.5 预测课程设计"

[Setup]
AppId={{8C3A2F71-5B4D-4E6A-9E31-7A0C5B2D6F18}
AppName={#AppName}
AppVersion={#AppVer}
AppVerName={#AppName} {#AppVer}
AppPublisher={#AppPub}
DefaultDirName={autopf}\{#AppShort}
DefaultGroupName={#AppName}
; 允许用户在向导第一页修改安装目录
DisableDirPage=no
; 取消「选择开始菜单文件夹」页，减少向导步数
DisableProgramGroupPage=yes
; 按用户安装，不需要管理员权限
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename={#AppShort}_Setup_v{#AppVer}
SetupIconFile=..\app\assets\app.ico
UninstallDisplayIcon={app}\{#AppShort}.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "chinese"; MessagesFile: "compiler:Default.isl"

[Tasks]
; 桌面快捷方式：默认不勾选，由用户自行决定
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: unchecked

[Files]
; onedir 产物整体复制（含 _internal 里的 model / assets / sample）
Source: "dist\{#AppShort}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppShort}.exe"
Name: "{group}\卸载 {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppShort}.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppShort}.exe"; Description: "立即运行 {#AppName}"; Flags: nowait postinstall skipifsilent