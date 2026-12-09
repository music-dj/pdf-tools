Unicode true
!include "MUI2.nsh"
!include "x64.nsh"

!define PRODUCT "PDF Master Pro"
!define VERSION "3.5.0"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDF Master Pro"

Name "${PRODUCT} ${VERSION}"
OutFile "dist\PDF-Master-Pro-v${VERSION}-Windows-x64-Setup.exe"
InstallDir "$LOCALAPPDATA\Programs\${PRODUCT}"
RequestExecutionLevel user
SetCompressor lzma
!define MUI_ICON "installer-icon.ico"
!define MUI_UNICON "engine pdf.ico"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${PRODUCT}"
VIAddVersionKey "FileDescription" "${PRODUCT} per-user installer"
VIAddVersionKey "FileVersion" "${VERSION}"

!define MUI_WELCOMEPAGE_TEXT "برمجة وتعديل الاستاذ محمد رائد$\r$\n$\r$\nThis wizard installs PDF Master Pro for your Windows account. It adds shortcuts to your desktop and Start menu."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TEXT "Installed to $INSTDIR. Open PDF Master Pro from the desktop or Start > All apps > PDF Master Pro."
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
    ${IfNot} ${RunningX64}
        MessageBox MB_ICONSTOP "PDF Master Pro requires 64-bit Windows."
        Abort
    ${EndIf}
    SetShellVarContext current
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\${PRODUCT}"
FunctionEnd

Section "Install"
    SetOutPath "$INSTDIR"
    File /r "dist\v${VERSION}\PDF Master Pro\*"
    WriteUninstaller "$INSTDIR\Uninstall.exe"
    ClearErrors
    CreateDirectory "$SMPROGRAMS\${PRODUCT}"
    CreateShortcut "$SMPROGRAMS\${PRODUCT}\${PRODUCT}.lnk" "$INSTDIR\PDF Master Pro.exe"
    ${IfNot} ${Errors}
        Delete "$SMPROGRAMS\${PRODUCT}.lnk"
        System::Call 'shell32::SHChangeNotify(i 2, i 5, w "$SMPROGRAMS\${PRODUCT}\${PRODUCT}.lnk", p 0)'
    ${Else}
        MessageBox MB_ICONEXCLAMATION "Could not create the Start menu shortcut. Open the app from $INSTDIR." /SD IDOK
    ${EndIf}

    ClearErrors
    CreateShortcut "$DESKTOP\${PRODUCT}.lnk" "$INSTDIR\PDF Master Pro.exe"
    ${IfNot} ${Errors}
        System::Call 'shell32::SHChangeNotify(i 2, i 5, w "$DESKTOP\${PRODUCT}.lnk", p 0)'
    ${Else}
        MessageBox MB_ICONEXCLAMATION "Could not create the desktop shortcut. Open the app from $INSTDIR." /SD IDOK
    ${EndIf}
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${PRODUCT}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${VERSION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

Section "Uninstall"
    SetShellVarContext current
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\${PRODUCT}"
    Delete "$DESKTOP\${PRODUCT}.lnk"
    Delete "$SMPROGRAMS\${PRODUCT}\${PRODUCT}.lnk"
    RMDir "$SMPROGRAMS\${PRODUCT}"
    Delete "$SMPROGRAMS\${PRODUCT}.lnk"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
    Delete "$INSTDIR\PDF Master Pro.exe"
    Delete "$INSTDIR\Uninstall.exe"
    RMDir /r "$INSTDIR\_internal"
    RMDir "$INSTDIR"
SectionEnd
