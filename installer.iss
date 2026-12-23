#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif

#ifndef BuildNumber
  #define BuildNumber "361"
#endif

#ifndef AppFolder
  #define AppFolder "ServerEtcher-1.0.0-Build361"
#endif

#define AppName "ServerEtcher"
#define AppPublisher "ServerEtcher"
#define AppExe AppFolder + ".exe"

[Setup]
; این شناسه را برای نسخه‌های بعدی ثابت نگه دار
AppId={{B7A43B51-8D4B-4E4C-9C19-8F8D6E4A1C20}

AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion} (Build {#BuildNumber})
AppPublisher={#AppPublisher}

DefaultDirName={autopf}\ServerEtcher
DefaultGroupName=ServerEtcher

OutputDir=Release
OutputBaseFilename=ServerEtcher-Setup-{#AppVersion}-Build{#BuildNumber}

SetupIconFile=serveretcher.ico
WizardImageFile=assets\installer\wizard-banner.bmp
WizardSmallImageFile=assets\installer\wizard-small.bmp

Compression=lzma2
SolidCompression=yes

WizardStyle=modern
WizardResizable=yes

PrivilegesRequired=admin
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64

UninstallDisplayName=ServerEtcher
UninstallDisplayIcon={app}\{#AppExe}

DisableProgramGroupPage=yes
ShowLanguageDialog=no

CloseApplications=yes
RestartApplications=no

VersionInfoVersion=1.0.0.0
VersionInfoCompany=ServerEtcher
VersionInfoDescription=ServerEtcher Installer
VersionInfoProductName=ServerEtcher
VersionInfoProductVersion={#AppVersion}

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; \
    Description: "Create a desktop shortcut"; \
    GroupDescription: "Additional shortcuts:"; \
    Flags: unchecked

[Files]
Source: "dist\{#AppFolder}\*"; \
    DestDir: "{app}"; \
    Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\ServerEtcher"; \
    Filename: "{app}\{#AppExe}"; \
    WorkingDir: "{app}"

Name: "{autodesktop}\ServerEtcher"; \
    Filename: "{app}\{#AppExe}"; \
    WorkingDir: "{app}"; \
    Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; \
    Description: "Launch ServerEtcher"; \
    WorkingDir: "{app}"; \
    Flags: postinstall nowait skipifsilent

[UninstallDelete]
; عمداً پوشه Cache و اطلاعات کاربر حذف نمی‌شوند.