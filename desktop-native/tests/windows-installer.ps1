# Use a disposable interactive Windows test profile. Never overwrite an existing installation.
param([Parameter(Mandatory=$true)][string]$Installer,
      [Parameter(Mandatory=$true)][string]$Sha256,
      [string]$PriorInstaller,
      [string]$PriorSha256,
      [string]$FixtureBridge,
      [switch]$CheckSignIn)
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$key="HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\Realm.Native.Codex"
$lnk=Join-Path ([Environment]::GetFolderPath('Programs')) "Realm (Codex).lnk"
if ((Test-Path $key) -or (Test-Path $lnk) -or (Get-Process -Name Realm -ErrorAction SilentlyContinue)) {
    throw 'Conflicting installation or running app. Use a disposable profile.'
}
$d=Join-Path $env:TEMP ("Realm QA " + [guid]::NewGuid().ToString('N'))
New-Item -Type Directory $d | Out-Null
$app=Join-Path $d Application
$setup=Join-Path $d 'setup-verified.exe'
Copy-Item -LiteralPath $Installer -Destination $setup
if ((Get-FileHash $setup).Hash -ne $Sha256) {throw 'Unexpected installer hash'}
$version=(Get-Item $setup).VersionInfo.ProductVersion
if (!$version) {throw 'Installer version missing'}
$first=$setup
if ($PriorInstaller) {
    $first=Join-Path $d 'prior-verified.exe'
    Copy-Item -LiteralPath $PriorInstaller -Destination $first
    if ((Get-FileHash $first).Hash -ne $PriorSha256) {throw 'Unexpected prior installer hash'}
}
$env:REALM_DATA_HOME=Join-Path $d 'Data'
$env:CODEX_HOME=Join-Path $d 'Isolated'
function AssertSuccess($ok,$text) { if(!$ok){throw $text}; Write-Output $text }
function TestLaunch([string]$label,[bool]$checkLocks,[bool]$checkUpdater=$false) {
    $exe=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath
    AssertSuccess ($exe -eq "$app\Current\Realm.exe") 'Start shortcut'
    $clock=[Diagnostics.Stopwatch]::StartNew()
    $p=Start-Process $exe -PassThru
    do {
        Start-Sleep -Milliseconds 100
        $p.Refresh()
        if ($p.HasExited) {throw "Exited before startup $($p.ExitCode)"}
    } until (($p.MainWindowTitle -eq 'Realm' -and $p.Responding) -or $clock.ElapsedMilliseconds -gt 30000)
    AssertSuccess ($p.MainWindowTitle -eq 'Realm' -and $p.Responding) "$label responsive in $($clock.ElapsedMilliseconds) ms"
    Start-Sleep -Seconds 3
    $p.Refresh()
    AssertSuccess (Test-Path "$env:REALM_DATA_HOME\launcher.log") "$label service started, GUI working set $([math]::Round($p.WorkingSet64/1MB)) MiB"
    if ($checkUpdater) {
        # Only a packaged launcher schedules discovery. The start timestamp
        # is persisted even offline, before the release service responds.
        $prefs="$env:REALM_DATA_HOME\preferences.ini"
        $watch=[Diagnostics.Stopwatch]::StartNew()
        do {
            Start-Sleep -Milliseconds 300
            $checked=(Test-Path $prefs) -and (Select-String -Quiet -Path $prefs -Pattern '^lastUpdateCheck=\d+')
        } until ($checked -or $p.HasExited -or $watch.ElapsedMilliseconds -gt 20000)
    }
    if ($checkLocks) {
        $second=Start-Process $exe -PassThru
        AssertSuccess ($second.WaitForExit(15000) -and $second.ExitCode -eq 0) 'Second instance redirected'
        $blocked=Start-Process $setup -ArgumentList '/S' -Wait -PassThru
        AssertSuccess ($blocked.ExitCode -eq 32) 'Setup blocked while Realm running'
        $p.Refresh()
        AssertSuccess (!$p.HasExited -and $p.Responding) 'Original session preserved'
    }
    AssertSuccess ($p.CloseMainWindow()) 'Quit via main window'
    AssertSuccess ($p.WaitForExit(15000)) 'Quit completed'
    AssertSuccess ($p.ExitCode -eq 0) "$label exit code $($p.ExitCode)"
    AssertSuccess (Test-Path "$env:REALM_DATA_HOME\preferences.ini") 'Preference persistence'
    if ($checkUpdater) { AssertSuccess $checked 'Packaged Realm.exe started automatic update discovery' }
}
Write-Output "Test location $d"
$install=Start-Process $first -ArgumentList "/S /D=$app" -Wait -PassThru
AssertSuccess ($install.ExitCode -eq 0 -and (Get-ItemProperty $key).InstallLocation -eq $app) 'Fresh install at test location'
TestLaunch 'Fresh' $false
$before=(Get-FileHash "$env:REALM_DATA_HOME\preferences.ini").Hash
$upgrade=Start-Process $setup -ArgumentList '/S /UPDATE' -Wait -PassThru
AssertSuccess ($upgrade.ExitCode -eq 0) "Update exit $($upgrade.ExitCode)"
AssertSuccess ((Get-ItemProperty $key).DisplayVersion -eq $version) "Version $version registered"
AssertSuccess ((Get-FileHash "$env:REALM_DATA_HOME\preferences.ini").Hash -eq $before) 'Preferences preserved through update'
TestLaunch 'Updated' $true
TestLaunch 'Relaunch' $false
$savedData=$env:REALM_DATA_HOME
try {
    $env:REALM_DATA_HOME=Join-Path $d 'Update check'
    TestLaunch 'Update check' $false $true
} finally {
    $env:REALM_DATA_HOME=$savedData
}
if ($CheckSignIn) {
    # The real helper generates a link. The test cancels without opening a browser.
    & "$app\Current\node.exe" "$PSScriptRoot\sign-in-smoke.mjs" "$app\Current"
    AssertSuccess ($LASTEXITCODE -eq 0) 'Isolated login and cancellation'
}
if ($FixtureBridge) {
    # Run the exact packaged modules with disposable upstream peers and no installed tools.
    $env:REALM_STAGE="$app\Current"
    $env:PATH="$env:REALM_STAGE;$env:PATH"
    New-Item -Type Directory "$d\tests" | Out-Null
    Copy-Item -LiteralPath $FixtureBridge -Destination "$d\tests\fixture-windows.exe"
    Copy-Item "$PSScriptRoot\fixture-*.cjs","$PSScriptRoot\fixture-upstream.mjs","$PSScriptRoot\service.test.mjs" "$d\tests"
    Copy-Item "$PSScriptRoot\..\..\updates\update.test.mjs","$env:REALM_STAGE\service.mjs","$env:REALM_STAGE\update.mjs","$env:REALM_STAGE\public.pem" $d
    & "$env:REALM_STAGE\node.exe" --test "$d\tests\service.test.mjs" "$d\update.test.mjs"
    AssertSuccess ($LASTEXITCODE -eq 0) 'Service and updater suite'
    # The Python suites add their source directory or its parent to sys.path.
    # Copy them outside the checkout so they can only find the installed modules.
    Copy-Item "$PSScriptRoot\gui.py","$PSScriptRoot\windows-integration.py","$PSScriptRoot\startup.py" "$d\tests"
    & "$env:REALM_STAGE\python.exe" -IB "$d\tests\gui.py" "$d\screens"
    AssertSuccess ($LASTEXITCODE -eq 0) 'Widget suite'
    & "$env:REALM_STAGE\python.exe" -IB "$d\tests\windows-integration.py"
    AssertSuccess ($LASTEXITCODE -eq 0) 'Window activation suite'
    & "$env:REALM_STAGE\python.exe" -IB "$d\tests\startup.py"
    AssertSuccess ($LASTEXITCODE -eq 0) 'Startup suite'
}
$uninstall=Start-Process "$app\Current\Uninstall.exe" -ArgumentList '/S' -Wait -PassThru
AssertSuccess ($uninstall.ExitCode -eq 0) "Uninstall exit $($uninstall.ExitCode)"
AssertSuccess (!(Test-Path $key)) 'Unregistered'
AssertSuccess (!(Test-Path $lnk)) 'Shortcut removed'
AssertSuccess (!(Test-Path "$app\Current\Realm.exe")) 'Executable removed'
AssertSuccess (Test-Path "$env:REALM_DATA_HOME\preferences.ini") 'Preferences retained'
Remove-Item -LiteralPath $d -Recurse -Force
Write-Output 'PASS'
