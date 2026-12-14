# Run in a disposable interactive Windows test profile only. Tests use a distinct install root.
param([Parameter(Mandatory=$true)][string]$Installer,
      [Parameter(Mandatory=$true)][string]$Sha256,
      [string]$PriorInstaller)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$d=Join-Path $env:TEMP RealmInstallerTest160
New-Item -Force -Type Directory $d | Out-Null
$setup=Join-Path $d 'setup-verified.exe'
Copy-Item -LiteralPath $Installer -Destination $setup -Force
if ((Get-FileHash $setup).Hash -ne $Sha256) {throw 'Unexpected installer hash'}
$key="HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Realm.Native.Codex"
$lnk=Join-Path ([Environment]::GetFolderPath('Programs')) "Realm (Codex).lnk"
$app=Join-Path $d Application
if (!(Test-Path $key)){
  if ((Test-Path $lnk) -or (Test-Path $app)) {throw 'Conflicting installation'}
  if (!$PriorInstaller) {$PriorInstaller=$setup}
  $install=Start-Process -FilePath $PriorInstaller -ArgumentList "/S /D=$app" -Wait -PassThru
  if ($install.ExitCode -ne 0) {throw 'Fresh install failed'}
}
$env:REALM_DATA_HOME=Join-Path $d 'Data-final'
$env:CODEX_HOME=Join-Path $d 'Isolated-final'
function LogText([string]$line){Write-Output $line}
function AssertSuccess($ok,$text) { if(!$ok){throw $text}; LogText $text }
try{
  LogText "Start $env:USERNAME $d"
  AssertSuccess ((Get-ItemProperty $key).InstallLocation -eq $app) 'Prior setup at test location'
  AssertSuccess ((Get-FileHash $setup).Hash -eq $Sha256) 'Final hash matches'
  $arg="/S /D=$app"
  $upgrade=Start-Process -FilePath $setup -ArgumentList $arg -Wait -PassThru
  AssertSuccess ($upgrade.ExitCode -eq 0) "Update exit $($upgrade.ExitCode)"
  AssertSuccess ((Get-ItemProperty $key).DisplayVersion -eq '1.6.0') 'Version registered'
  $exe=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath
  AssertSuccess ($exe -eq "$app\Current\Realm.exe") 'Start shortcut'
  $p=Start-Process $exe -PassThru
  Start-Sleep -Seconds 9
  $p.Refresh()
  AssertSuccess ($p.MainWindowTitle -eq 'Realm' -and $p.Responding) "Visible window $($p.MainWindowTitle)"
  AssertSuccess (Test-Path "$env:REALM_DATA_HOME\launcher.log") "Service started"
  AssertSuccess ($p.CloseMainWindow()) 'Quit via main window'
  AssertSuccess ($p.WaitForExit(9000)) 'Exited'
  AssertSuccess (Test-Path "$env:REALM_DATA_HOME\preferences.ini") 'Preference persistence'
  $p=Start-Process $exe -PassThru
  Start-Sleep -Seconds 6
  AssertSuccess ($p.MainWindowTitle -eq 'Realm' -and $p.Responding) 'Relaunch'
  AssertSuccess ($p.CloseMainWindow()) 'Second quit'
  AssertSuccess ($p.WaitForExit(9000)) 'Second exit'
  $uninstall=Start-Process -FilePath "$app\Current\Uninstall.exe" -ArgumentList '/S' -Wait -PassThru
  AssertSuccess ($uninstall.ExitCode -eq 0) "Uninstall exit $($uninstall.ExitCode)"
  AssertSuccess (!(Test-Path $key)) 'Unregistered'
  AssertSuccess (!(Test-Path $lnk)) 'Shortcut removed'
  AssertSuccess (!(Test-Path "$app\Current\Realm.exe")) 'Executable removed'
  AssertSuccess (Test-Path "$env:REALM_DATA_HOME\preferences.ini") 'Preferences retained'
  LogText 'PASS'
} catch {throw}
