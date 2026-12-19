Unicode true
RequestExecutionLevel user
ManifestDPIAware true
ManifestSupportedOS all
CRCCheck force
SetCompressor zlib
Name "Realm"
Caption "Realm Setup"
OutFile "Realm-1.6.2-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\Realm Native"
BrandingText "Realm  1.6.2"
VIProductVersion "1.6.2.0"
VIAddVersionKey "ProductName" "Realm"
VIAddVersionKey "FileDescription" "Realm for Windows"
VIAddVersionKey "FileVersion" "1.6.2"
VIAddVersionKey "ProductVersion" "1.6.2"
VIAddVersionKey "LegalCopyright" "Realm"
!include MUI2.nsh
!include WinVer.nsh
!include x64.nsh
!include WordFunc.nsh
!include FileFunc.nsh
!include size.nsh

!define ARP "Software\Microsoft\Windows\CurrentVersion\Uninstall\Realm.Native.Codex"
!define SHORTCUT "Realm (Codex).lnk"
!define MUI_ICON "realm.ico"
!define MUI_UNICON "realm.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEFINISHPAGE_BITMAP "summit.bmp"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "summit.bmp"
!define MUI_WELCOMEPAGE_TITLE "Realm for Windows"
!define MUI_WELCOMEPAGE_TEXT "Switch Codex accounts and check your usage limits.$\r$\n$\r$\nRealm installs for your Windows account. Your existing Realm sign-ins and settings stay in place.$\r$\n$\r$\nClose Realm before you continue."
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_TITLE "Realm is ready"
!define MUI_FINISHPAGE_TEXT "Find Realm (Codex) in Start."
!define MUI_FINISHPAGE_RUN "$INSTDIR\Current\Realm.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Realm"
!define MUI_FINISHPAGE_SHOWREADME
!define MUI_FINISHPAGE_SHOWREADME_NOTCHECKED
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Create a desktop shortcut"
!define MUI_FINISHPAGE_SHOWREADME_FUNCTION DesktopShortcut
!insertmacro MUI_PAGE_FINISH
!define MUI_UNCONFIRMPAGE_TEXT_TOP "Remove Realm and its bundled components? Your settings and saved profiles will stay on this PC."
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH
!insertmacro MUI_LANGUAGE "English"

Var target
Var previous
Var staging
Var upgrade
Var lock
Var relaunch

!macro StopSetup code message
    ${If} $relaunch == 1
        ; An explicit restart closes the old window. Keep failures visible.
        MessageBox MB_ICONSTOP|MB_OK "${message}"
    ${Else}
        MessageBox MB_ICONSTOP|MB_OK "${message}" /SD IDOK
    ${EndIf}
    SetErrorLevel ${code}
    Abort
!macroend
!macro AppIdle
  check_app:
    System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\Realm.Native.Codex.Running") p.r1'
    ${If} $1 != 0
        System::Call 'kernel32::CloseHandle(p r1)'
        ${If} $relaunch == 1
            MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "Close Realm, then choose Retry." IDRETRY check_app
        ${Else}
            MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "Close Realm, then choose Retry." /SD IDCANCEL IDRETRY check_app
        ${EndIf}
        SetErrorLevel 32
        Abort
    ${EndIf}
!macroend

!macro SetupLock
    SetShellVarContext current
    SetRegView 64
    System::Call 'kernel32::CreateMutexW(p 0, i 0, w "Local\Realm.Native.Codex.Setup") p.r1 ?e'
    Pop $0
    StrCpy $lock $1
    ${If} $0 == 183
    ${OrIf} $lock == 0
        !insertmacro StopSetup 1618 "Another Realm setup is running. Please wait for it to finish."
    ${EndIf}
!macroend

Function .onInit
    ${GetParameters} $R0
    ClearErrors
    ${GetOptions} $R0 "/UPDATE" $R1
    ${IfNot} ${Errors}
        ClearErrors
        ${GetOptions} $R0 "/RELAUNCH" $R1
        ${IfNot} ${Errors}
            StrCpy $relaunch 1
        ${EndIf}
        StrCpy $R2 120
        wait_for_exit:
        System::Call 'kernel32::OpenMutexW(i 0x100000, i 0, w "Local\Realm.Native.Codex.Running") p.r1'
        ${If} $1 != 0
            System::Call 'kernel32::CloseHandle(p r1)'
            Sleep 250
            IntOp $R2 $R2 - 1
            IntCmp $R2 0 busy_exit wait_for_exit wait_for_exit
            busy_exit:
                !insertmacro StopSetup 32 "Realm is still running. Finish your work and retry the update."
        ${EndIf}
        Sleep 500
    ${EndIf}
    ClearErrors
    ${IfNot} ${AtLeastWin10}
        !insertmacro StopSetup 1633 "Realm needs Windows 10 or later."
    ${EndIf}
    ${If} ${IsNativeARM64}
        SetRegView 64
        ReadRegStr $0 HKLM "SOFTWARE\Microsoft\Windows NT\CurrentVersion" "CurrentBuildNumber"
        ${If} $0 < 22000
            !insertmacro StopSetup 1633 "Windows on Arm requires Windows 11 with x64 app support."
        ${EndIf}
    ${ElseIfNot} ${IsNativeAMD64}
        !insertmacro StopSetup 1633 "This package requires an x64-compatible Windows PC."
    ${EndIf}
    !insertmacro SetupLock
    ReadRegStr $0 HKCU "${ARP}" "InstallLocation"
    StrCpy $upgrade 0
    ${If} $0 != ""
        StrCpy $INSTDIR $0
        StrCpy $upgrade 1
        ReadRegStr $0 HKCU "${ARP}" "DisplayVersion"
        ${VersionCompare} "$0" "1.6.2" $1
        ${If} $1 == 1
            !insertmacro StopSetup 1638 "A newer version of Realm is already installed."
        ${EndIf}
    ${Else}
        IfFileExists "$INSTDIR\Current\*.*" conflict
        IfFileExists "$SMPROGRAMS\${SHORTCUT}" conflict
        Return
        conflict:
            !insertmacro StopSetup 1638 "The installation directory or shortcut is in use by another application. Setup left it unchanged."
    ${EndIf}
FunctionEnd

Function DesktopShortcut
    IfFileExists "$DESKTOP\${SHORTCUT}" done
    ClearErrors
    SetOutPath "$INSTDIR\Current"
    CreateShortCut "$DESKTOP\${SHORTCUT}" "$INSTDIR\Current\Realm.exe"
    IfErrors 0 saved
    MessageBox MB_ICONINFORMATION|MB_OK "Windows could not create a desktop shortcut. Open Realm from Start." /SD IDOK
    Return
    saved:
        WriteRegDWORD HKCU "${ARP}" "DesktopShortcut" 1
    done:
FunctionEnd

Section "Realm"
    !insertmacro AppIdle
    ClearErrors
    CreateDirectory "$INSTDIR"
    GetTempFileName $staging "$INSTDIR"
    IfErrors fail
    Delete "$staging"
    CreateDirectory "$staging"
    IfErrors fail
    SetOutPath "$staging"
    IfErrors fail
    File /r "${PAYLOAD}/*"
    WriteUninstaller "$staging\Uninstall.exe"
    IfErrors fail
    SetOutPath "$TEMP"
    StrCpy $previous ""
    ${If} $upgrade == 1
    ${AndIf} ${FileExists} "$INSTDIR\Current\*.*"
        GetTempFileName $previous "$INSTDIR"
        IfErrors fail
        Delete "$previous"
        Rename "$INSTDIR\Current" "$previous"
        IfErrors fail
    ${EndIf}
    Rename "$staging" "$INSTDIR\Current"
    IfErrors restore
    SetOutPath "$INSTDIR\Current"
    CreateShortCut "$SMPROGRAMS\${SHORTCUT}" "$INSTDIR\Current\Realm.exe"
    WriteRegStr HKCU "${ARP}" "DisplayName" "Realm (Codex)"
    WriteRegStr HKCU "${ARP}" "DisplayVersion" "1.6.2"
    WriteRegStr HKCU "${ARP}" "Publisher" "Realm"
    WriteRegStr HKCU "${ARP}" "DisplayIcon" "$INSTDIR\Current\Realm.exe"
    WriteRegStr HKCU "${ARP}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${ARP}" "UninstallString" '"$INSTDIR\Current\Uninstall.exe"'
    WriteRegStr HKCU "${ARP}" "QuietUninstallString" '"$INSTDIR\Current\Uninstall.exe" /S'
    WriteRegDWORD HKCU "${ARP}" "EstimatedSize" ${KB}
    WriteRegDWORD HKCU "${ARP}" "NoModify" 1
    WriteRegDWORD HKCU "${ARP}" "NoRepair" 1
    IfErrors registration_error
    ${If} $previous != ""
        StrCpy $target $previous
        !include "remove-files.nsh"
        Delete "$target\Uninstall.exe"
        RMDir "$target"
    ${EndIf}
    Goto end
    registration_error:
        !insertmacro StopSetup 1603 "Windows could not finish registering Realm. Check your profile permissions and rerun setup."
    restore:
        ${If} $previous != ""
            Rename "$previous" "$INSTDIR\Current"
        ${EndIf}
    fail:
        ${If} $staging != ""
            StrCpy $target $staging
            !include "remove-files.nsh"
            Delete "$target\Uninstall.exe"
            RMDir "$target"
        ${EndIf}
        !insertmacro StopSetup 1603 "Windows could not install Realm. Check free space and folder permissions, close Realm and try again."
    end:
        ; The finish page can start Realm before NSIS exits.
        StrCpy $1 $lock
        System::Call 'kernel32::CloseHandle(p r1)'
        ${If} $relaunch == 1
            SetOutPath "$INSTDIR\Current"
            ClearErrors
            Exec '"$INSTDIR\Current\Realm.exe"'
            ${If} ${Errors}
                MessageBox MB_ICONINFORMATION|MB_OK "Realm was updated. Reopen it from Start."
            ${EndIf}
        ${EndIf}
SectionEnd

Function un.onInit
    !insertmacro SetupLock
    ReadRegStr $0 HKCU "${ARP}" "InstallLocation"
    ${If} $0 == ""
    ${OrIf} "$0\Current" != "$INSTDIR"
        !insertmacro StopSetup 1605 "This copy of Realm does not match the registered installation."
    ${EndIf}
FunctionEnd

Section "Uninstall"
    !insertmacro AppIdle
    SetOutPath "$TEMP"
    ClearErrors
    Delete "$INSTDIR\Realm.exe"
    IfErrors locked
    StrCpy $target "$INSTDIR"
    !include "remove-files.nsh"
    ReadRegDWORD $0 HKCU "${ARP}" "DesktopShortcut"
    ${If} $0 == 1
        Delete "$DESKTOP\${SHORTCUT}"
    ${EndIf}
    Delete "$SMPROGRAMS\${SHORTCUT}"
    Delete "$INSTDIR\Uninstall.exe"
    DeleteRegKey HKCU "${ARP}"
    RMDir "$INSTDIR"
    RMDir "$INSTDIR\.."
    Goto done
    locked:
        !insertmacro StopSetup 32 "Windows is still using Realm. Close the app and try again."
    done:
SectionEnd
