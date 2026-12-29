# Installs the toolchain inside the build VM, one step per call. install-build-vm.py runs it
# through the guest agent as SYSTEM, with $Step set. Every step can be repeated.
$ErrorActionPreference = 'Stop'
$dl = 'C:\sensus\dl'
$vs = 'C:\Program Files (x86)\Microsoft Visual Studio 9.0'
$sdk = 'C:\sensus\toradexsdk'

function Disc($file) {   # the CD drive that holds this file
    foreach ($d in [IO.DriveInfo]::GetDrives()) { if ($d.IsReady -and (Test-Path (Join-Path $d.Name $file))) { return $d.Name } }
    throw "no disc with $file"
}
function Run($exe, $arguments, $ok = @(0, 3010, 1641)) {
    $p = Start-Process $exe -ArgumentList $arguments -Wait -PassThru
    "$([IO.Path]::GetFileName($exe)) exit $($p.ExitCode)"
    if ($ok -notcontains $p.ExitCode) { throw "$exe failed with $($p.ExitCode)" }
}
function AsUser($exe, $arguments) {   # these installers need the logged-on desktop, not a service
    $act = if ($arguments) { New-ScheduledTaskAction -Execute $exe -Argument $arguments } else { New-ScheduledTaskAction -Execute $exe }
    $who = New-ScheduledTaskPrincipal -UserId build -LogonType Interactive -RunLevel Highest
    $set = New-ScheduledTaskSettingsSet -ExecutionTimeLimit 0 -AllowStartIfOnBatteries
    Register-ScheduledTask sensus -Action $act -Principal $who -Settings $set -Force | Out-Null
    Start-ScheduledTask sensus
}

switch ($Step) {
    'dotnet' {
        if ((Get-WindowsOptionalFeature -Online -FeatureName NetFx3).State -ne 'Enabled') {
            $src = (Disc 'sources\sxs') + 'sources\sxs'
            Enable-WindowsOptionalFeature -Online -FeatureName NetFx3 -All -LimitAccess -Source $src -NoRestart | Out-Null
        }
        "NetFx3 $((Get-WindowsOptionalFeature -Online -FeatureName NetFx3).State)"
    }
    'files' {
        New-Item -ItemType Directory -Force $dl | Out-Null
        Copy-Item ((Disc 'sensus\first-logon.cmd') + 'sensus\*') $dl -Recurse -Force
        "copied $((Get-ChildItem $dl -File).Count) files"
    }
    'vs2008' { AsUser ((Disc 'Setup\setup.exe') + 'Setup\setup.exe') '/q /full /norestart'; 'started' }
    'vs2008-check' {
        if (Get-Process setup -ErrorAction SilentlyContinue) { 'busy' }
        elseif (Test-Path "$vs\VC\bin\cl.exe") { 'done' } else { 'failed' }
    }
    'sp1' { AsUser ((Disc 'vs90sp1\SPInstaller.exe') + 'vs90sp1\SPInstaller.exe') '/q /norestart'; 'started' }
    'sp1-check' {
        if (Get-Process SPInstaller, msiexec -ErrorAction SilentlyContinue | Where-Object { $_.SessionId -ne 0 }) { 'busy' }
        elseif ((Get-Item "$vs\VC\bin\cl.exe").VersionInfo.FileVersion -like '15.00.30729*') { 'done' } else { 'failed' }
    }
    'wec7' { AsUser ((Disc 'WindowsEmbeddedCompact7.exe') + 'WindowsEmbeddedCompact7.exe') ''; 'started' }
    'wec7-check' {
        $have = (Test-Path 'C:\WINCE700\sdk\bin\i386\arm\cl.exe') -and (Test-Path 'C:\WINCE700\others\cecrt\altcecrt\altcecrt.h')
        if (Get-Process WindowsEmbeddedCompact7 -ErrorAction SilentlyContinue) { if ($have) { 'finishing' } else { 'busy' } }
        elseif ($have) { 'done' } else { 'closed' }
    }
    'updates' {
        Run "$dl\vs90sp1-kb2483802-x86.exe" '/q /norestart' @(0, 3010, 1641, 1642)
        Run msiexec.exe "/i `"$dl\vs2008-wec7-device.msi`" /qn /norestart"
        Run msiexec.exe "/i `"$dl\python-2.7.18.amd64.msi`" /qn /norestart ALLUSERS=1 TARGETDIR=C:\Python27"
        Run msiexec.exe "/i `"$dl\strawberry-perl.msi`" /qn /norestart"
    }
    'sdk' {
        Expand-Archive "$dl\toradex-ce7-sdk.zip" $dl -Force
        $msi = (Get-ChildItem $dl -Filter 'Toradex_CE7_SDK*.msi')[0].FullName
        Remove-Item $sdk -Recurse -Force -ErrorAction SilentlyContinue
        # Unpacked, not installed: Qt's build only needs the headers and libraries.
        Run msiexec.exe "/a `"$msi`" /qn TARGETDIR=$sdk"
        & C:\Python27\python.exe "$dl\build-box\qt\fix-ce-sdk.py"
        if ($LASTEXITCODE) { throw 'fix-ce-sdk.py failed' }
        # qmake looks the SDK up in this file, which Visual Studio normally writes for an installed SDK.
        New-Item -ItemType Directory -Force "$vs\VC\vcpackages" | Out-Null
        $inc = "$sdk\Toradex_CE700\Include\ARMv4I"; $lib = "$sdk\Toradex_CE700\Lib\ARMv4I"
        @"
<?xml version="1.0" encoding="utf-8"?>
<VCPlatformConfigurationFile>
  <Platform>
    <PlatformName>Toradex_CE700 (armv4i)</PlatformName>
    <OSMajorVersion>7</OSMajorVersion>
    <OSMinorVersion>0</OSMinorVersion>
    <Directories Include="$inc" Library="$lib" Path="C:\WINCE700\sdk\bin\i386\arm;C:\WINCE700\sdk\bin\i386"/>
  </Platform>
</VCPlatformConfigurationFile>
"@ | Set-Content "$vs\VC\vcpackages\WCE.VCPlatform.config" -Encoding ASCII   # qmake cannot read a byte order mark
        'SDK ready'
    }
    'qt' {
        Remove-Item C:\sensus\qt.log -Force -ErrorAction SilentlyContinue
        $line = '/c ""{0}\build-box\qt\build-qt.bat" > C:\sensus\qt.log 2>&1"' -f $dl
        Start-Process cmd.exe -ArgumentList $line -WindowStyle Hidden
        'started'
    }
    'qt-check' {
        $busy = Get-CimInstance Win32_Process -Filter "Name='cmd.exe'" | Where-Object { $_.CommandLine -match 'build-qt\.bat' }
        $tail = @(Get-Content C:\sensus\qt.log -Tail 15 -ErrorAction SilentlyContinue)
        if ($busy) { 'busy'; Select-String '^== ' C:\sensus\qt.log | Select-Object -Last 1 | ForEach-Object { $_.Line } }
        elseif ($tail -contains 'QT_OK') { 'done' } else { 'failed'; $tail }
    }
    default { throw "unknown step $Step" }
}
