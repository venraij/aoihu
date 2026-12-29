# Collect a runnable bench package from build-bench.bat's output, the CE7 Qt build and
# Platform Builder. Runs in the build VM; guest.py package fetches the zip.
# The result contains third-party binaries: keep it out of git, and never put it on a car.
$ErrorActionPreference = 'Stop'
$root = 'C:\sensus\emulation'; $qt = 'C:\Qt5.1\qt-toradex-ce7-arm-5.1.0'
$pkg = "$root\package"; $app = "$pkg\app"
Remove-Item $pkg, "$root\bench-app.zip" -Recurse -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory "$app\platforms", "$app\QtQuick" | Out-Null

Copy-Item "$root\FileExport_app\data" $pkg -Recurse
foreach ($n in 'ManifestFile.ini', 'icon.png', 'tile.png', 'qml') { Copy-Item "$root\FileExport_app\app\$n" $app -Recurse }
Copy-Item "$root\out\*" $app -Exclude softgl
Copy-Item "$root\out\softgl" $pkg -Recurse   # install-wince-vm.py picks one of the two GL drivers

foreach ($n in 'Core', 'Gui', 'Network', 'Qml', 'Quick', 'V8', 'Widgets') { Copy-Item "$qt\bin\Qt5$n.dll" $app }
Copy-Item "$qt\plugins\platforms\qwindows.dll" "$app\platforms"
Copy-Item "$qt\qml\QtQuick.2" $app -Recurse
foreach ($n in 'Window.2', 'Controls', 'Layouts', 'PrivateWidgets') { Copy-Item "$qt\qml\QtQuick\$n" "$app\QtQuick" -Recurse }

Compress-Archive "$pkg\*" "$root\bench-app.zip" -Force
"packaged $((Get-ChildItem $pkg -Recurse -File).Count) files"
