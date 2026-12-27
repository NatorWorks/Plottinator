; Installer für Windows 10 und 11 (64 Bit). Installiert nur für den angemeldeten Benutzer, ohne Administratorrechte.
Unicode true
SetCompressor /SOLID lzma
SetCompressorDictSize 64
!include MUI2.nsh
!include x64.nsh
!include WinVer.nsh
!include FileFunc.nsh
!define UN "Software\Microsoft\Windows\CurrentVersion\Uninstall\Plottinator"
Name "Plottinator"
OutFile "${AUS}"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\Plottinator"
InstallDirRegKey HKCU "${UN}" "InstallLocation"
BrandingText "Plottinator ${V}"
VIProductVersion "${V4}"
VIAddVersionKey ProductName "Plottinator"
VIAddVersionKey FileDescription "Plottinator Setup"
VIAddVersionKey FileVersion "${V}"
VIAddVersionKey ProductVersion "${V}"
VIAddVersionKey LegalCopyright "© 2026 Sascha Pape"
!define MUI_ICON "${STAGE}/plottinator.ico"
!define MUI_UNICON "${STAGE}/plottinator.ico"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "${STAGE}/lizenzen/LICENSE.txt"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\Plottinator.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_COMPONENTS
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "German"
!insertmacro MUI_LANGUAGE "English"
LangString Alt ${LANG_GERMAN} "Plottinator braucht Windows 10 (Version 1809) oder neuer in der 64-Bit-Ausgabe."
LangString Alt ${LANG_ENGLISH} "Plottinator requires Windows 10 (version 1809) or later, 64-bit edition."
LangString Laeuft ${LANG_GERMAN} "Plottinator läuft noch. Bitte das Programm schließen und dann auf Wiederholen klicken."
LangString Laeuft ${LANG_ENGLISH} "Plottinator is still running. Please close it and then click Retry."
LangString SProg ${LANG_GERMAN} "Plottinator (erforderlich)"
LangString SProg ${LANG_ENGLISH} "Plottinator (required)"
LangString SDesk ${LANG_GERMAN} "Symbol auf dem Desktop"
LangString SDesk ${LANG_ENGLISH} "Desktop icon"
LangString SDatei ${LANG_GERMAN} "Entwürfe (.plott) mit Plottinator öffnen"
LangString SDatei ${LANG_ENGLISH} "Open designs (.plott) with Plottinator"
LangString SDaten ${LANG_GERMAN} "Auch Einstellungen und Bibliothek löschen"
LangString SDaten ${LANG_ENGLISH} "Also delete settings and library"
LangString Typ ${LANG_GERMAN} "Plottinator-Entwurf"
LangString Typ ${LANG_ENGLISH} "Plottinator design"

!macro Zu un
Function ${un}Zu
  ; Läuft das Programm noch, ist seine Datei gesperrt
  nochmal:
  IfFileExists "$INSTDIR\Plottinator.exe" 0 fertig
  ClearErrors
  FileOpen $0 "$INSTDIR\Plottinator.exe" a
  IfErrors 0 frei
  MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "$(Laeuft)" /SD IDCANCEL IDRETRY nochmal
  SetErrorLevel 2
  Quit
  frei:
  FileClose $0
  fertig:
FunctionEnd
!macroend
!insertmacro Zu ""
!insertmacro Zu "un."

Section "$(SProg)" P
  SectionIn RO
  Call Zu
  ; Alte Fassung zuerst sauber entfernen (Einstellungen bleiben)
  IfFileExists "$INSTDIR\uninstall.exe" 0 neu
    ExecWait '"$INSTDIR\uninstall.exe" /S _?=$INSTDIR'
    Delete "$INSTDIR\uninstall.exe"
  neu:
  SetOutPath "$INSTDIR"
  File /r "${STAGE}/*.*"
  WriteUninstaller "$INSTDIR\uninstall.exe"
  CreateShortCut "$SMPROGRAMS\Plottinator.lnk" "$INSTDIR\Plottinator.exe"
  WriteRegStr HKCU "${UN}" "DisplayName" "Plottinator"
  WriteRegStr HKCU "${UN}" "DisplayVersion" "${V}"
  WriteRegStr HKCU "${UN}" "Publisher" "Sascha Pape"
  WriteRegStr HKCU "${UN}" "DisplayIcon" "$INSTDIR\Plottinator.exe"
  WriteRegStr HKCU "${UN}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UN}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${UN}" "QuietUninstallString" '"$INSTDIR\uninstall.exe" /S'
  WriteRegDWORD HKCU "${UN}" "NoModify" 1
  WriteRegDWORD HKCU "${UN}" "NoRepair" 1
  WriteRegDWORD HKCU "${UN}" "EstimatedSize" ${GROESSE}
SectionEnd
Section "$(SDesk)" D
  CreateShortCut "$DESKTOP\Plottinator.lnk" "$INSTDIR\Plottinator.exe"
SectionEnd
Section "$(SDatei)" T
  WriteRegStr HKCU "Software\Classes\.plott" "" "Plottinator.Entwurf"
  WriteRegStr HKCU "Software\Classes\Plottinator.Entwurf" "" "$(Typ)"
  WriteRegStr HKCU "Software\Classes\Plottinator.Entwurf\DefaultIcon" "" "$INSTDIR\Plottinator.exe,0"
  WriteRegStr HKCU "Software\Classes\Plottinator.Entwurf\shell\open\command" "" '"$INSTDIR\Plottinator.exe" "%1"'
  ${RefreshShellIcons}
SectionEnd

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
  ${OrIfNot} ${AtLeastBuild} 17763
    MessageBox MB_ICONSTOP "$(Alt)" /SD IDOK
    Abort
  ${EndIf}
  !insertmacro MUI_LANGDLL_DISPLAY
FunctionEnd

Section "un.Plottinator" UP
  SectionIn RO
  Call un.Zu
  SetOutPath "$TEMP"
  !include "${LISTE}"
  Delete "$INSTDIR\uninstall.exe"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\Plottinator.lnk"
  Delete "$DESKTOP\Plottinator.lnk"
  DeleteRegKey HKCU "${UN}"
  ReadRegStr $0 HKCU "Software\Classes\.plott" ""
  StrCmp $0 "Plottinator.Entwurf" 0 weiter
    DeleteRegKey HKCU "Software\Classes\.plott"
  weiter:
  DeleteRegKey HKCU "Software\Classes\Plottinator.Entwurf"
  ${un.RefreshShellIcons}
SectionEnd
Section /o "un.$(SDaten)" UD
  RMDir /r "$LOCALAPPDATA\plottinator"
SectionEnd
