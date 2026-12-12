; 专注记 FocusPen 安装脚本（NSIS 3, per-user, 免管理员）
Unicode true
!include "MUI2.nsh"
!include "FileFunc.nsh"

!define APP_NAME "专注记"
!define APP_ID "FocusPen"
!define APP_VERSION "1.4.2"
!define APP_PUBLISHER "FocusPen"
!define APP_EXE "FocusPen.exe"
!define REG_UNINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\FocusPen"

Name "${APP_NAME}"
OutFile "..\专注记_v${APP_VERSION}_x64_Setup.exe"
InstallDir "D:\software\tools\FocusPen"
InstallDirRegKey HKCU "Software\FocusPen" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "${APP_NAME} ${APP_VERSION}"

VIProductVersion "1.4.2.0"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "CompanyName" "${APP_PUBLISHER}"
VIAddVersionKey "FileDescription" "专注记 安装程序"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "LegalCopyright" "Copyright (c) 2026 FocusPen"

!define MUI_ICON "..\assets\icon.ico"
!define MUI_UNICON "..\assets\icon.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "立刻打开专注记"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "SimpChinese"

Section "Install"
    nsExec::Exec 'taskkill /IM FocusPen.exe /F'
    SetOutPath "$INSTDIR"
    File /r "..\dist\FocusPen\*.*"

    WriteUninstaller "$INSTDIR\Uninstall.exe"

    CreateShortcut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
    CreateDirectory "$SMPROGRAMS\${APP_NAME}"
    CreateShortcut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
    CreateShortcut "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"

    WriteRegStr HKCU "Software\FocusPen" "InstallDir" "$INSTDIR"

    WriteRegStr HKCU "${REG_UNINST}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "${REG_UNINST}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "${REG_UNINST}" "Publisher" "${APP_PUBLISHER}"
    WriteRegStr HKCU "${REG_UNINST}" "DisplayIcon" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "${REG_UNINST}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${REG_UNINST}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "${REG_UNINST}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
    WriteRegDWORD HKCU "${REG_UNINST}" "NoModify" 1
    WriteRegDWORD HKCU "${REG_UNINST}" "NoRepair" 1
    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD HKCU "${REG_UNINST}" "EstimatedSize" "$0"

    ; .pen 文件关联
    WriteRegStr HKCU "Software\Classes\.pen" "" "FocusPen.Document"
    WriteRegStr HKCU "Software\Classes\FocusPen.Document" "" "专注记 手写稿"
    WriteRegStr HKCU "Software\Classes\FocusPen.Document\DefaultIcon" "" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "Software\Classes\FocusPen.Document\shell\open\command" "" '"$INSTDIR\${APP_EXE}" "%1"'

    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, i 0, i 0)'
SectionEnd

Section "Uninstall"
    nsExec::Exec 'taskkill /IM FocusPen.exe /F'
    Delete "$DESKTOP\${APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
    Delete "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_NAME}.lnk"
    RMDir "$SMPROGRAMS\${APP_NAME}"

    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$INSTDIR"

    DeleteRegKey HKCU "${REG_UNINST}"
    DeleteRegKey HKCU "Software\FocusPen"
    DeleteRegKey HKCU "Software\Classes\FocusPen.Document"

    ReadRegStr $0 HKCU "Software\Classes\.pen" ""
    StrCmp $0 "FocusPen.Document" 0 +2
    DeleteRegKey HKCU "Software\Classes\.pen"

    System::Call 'shell32::SHChangeNotify(i 0x08000000, i 0, i 0, i 0)'
SectionEnd
