; Inno Setup script for the DQuestReview Windows installer.
; Build after PyInstaller:  iscc /DAppVersion=1.0.0 packaging\DQuestReview.iss
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef AppVersionNum
  #define AppVersionNum "1.0.0.0"
#endif

[Setup]
AppId={{4F0BDC85-5777-547F-A20F-8F3F6975DE44}
AppName=DQuestReview
AppVersion={#AppVersion}
AppPublisher=Data Quest Consults Ltd
AppPublisherURL=https://dquest-research-analytics.github.io/DQuestReview/
AppSupportURL=https://github.com/DQUEST-RESEARCH-ANALYTICS/DQuestReview/issues
AppCopyright=Copyright (c) 2026 Data Quest Consults Ltd. All rights reserved.
VersionInfoVersion={#AppVersionNum}
VersionInfoCompany=Data Quest Consults Ltd
VersionInfoDescription=DQuestReview installer
VersionInfoProductName=DQuestReview
VersionInfoProductTextVersion={#AppVersion}
VersionInfoCopyright=Copyright (c) 2026 Data Quest Consults Ltd. All rights reserved.
DefaultDirName={autopf}\DQuestReview
DefaultGroupName=DQuestReview
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
OutputDir=..\dist
OutputBaseFilename=DQuestReview-Setup-{#AppVersion}
SetupIconFile=..\dquest\static\dquest.ico
UninstallDisplayIcon={app}\DQuestReview.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
WizardImageFile=images\wizard-100.bmp,images\wizard-125.bmp,images\wizard-150.bmp,images\wizard-175.bmp,images\wizard-200.bmp
WizardSmallImageFile=images\wizard-small-100.bmp,images\wizard-small-125.bmp,images\wizard-small-150.bmp,images\wizard-small-175.bmp,images\wizard-small-200.bmp
WizardImageStretch=no
WizardImageBackColor=$37190C
ArchitecturesInstallIn64BitMode=x64compatible

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\DQuestReview\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\DQuestReview"; Filename: "{app}\DQuestReview.exe"
Name: "{group}\Uninstall DQuestReview"; Filename: "{uninstallexe}"
Name: "{autodesktop}\DQuestReview"; Filename: "{app}\DQuestReview.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\DQuestReview.exe"; Description: "Start DQuestReview"; Flags: nowait postinstall skipifsilent

; Review data in %APPDATA%\DQuestReview is kept on uninstall on purpose.
