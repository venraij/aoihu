@echo off
rem Build Qt 5.1.0 for CE 7 ARM: the modules the bench needs. Runs in the build VM.
rem Usage: build-qt.bat [WORK] [PREFIX] [DOWNLOADS]
setlocal
set "WORK=%~1"
set "PREFIX=%~2"
set "DL=%~3"
if "%WORK%"=="" set "WORK=C:\Qt"
if "%PREFIX%"=="" set "PREFIX=C:\Qt5.1\qt-toradex-ce7-arm-5.1.0"
if "%DL%"=="" set "DL=C:\sensus\dl"
set "SRC=%WORK%\qt-everywhere-opensource-src-5.1.0"
set "BUILD=%WORK%\qt-toradex-build-5.1"
set "SPEC=wince70-toradex-armv4i-msvc2008"

set "VS=C:\Program Files (x86)\Microsoft Visual Studio 9.0"
set "WSDK=C:\Program Files\Microsoft SDKs\Windows\v6.0A"
set "SYS=C:\Windows\System32"
set "PATH=%VS%\VC\bin;%VS%\Common7\IDE;%WSDK%\bin;C:\Python27;C:\Strawberry\perl\bin;%SYS%;C:\Windows;%SYS%\WindowsPowerShell\v1.0"
set "INCLUDE=%VS%\VC\include;%WSDK%\Include"
set "LIB=%VS%\VC\lib;%WSDK%\Lib"
rem qmake finds the CE SDK through these and VC\vcpackages\WCE.VCPlatform.config
set "VCInstallDir=%VS%\VC"
set "CE_SDK_DIR=C:\sensus\toradexsdk\Toradex_CE700"
set "CE_SDK=Toradex_CE700"
set "CE_ARCH=armv4i"
rem use every core
set "CL=/MP"

if exist "%BUILD%\configured.txt" goto build
echo == unpack
if exist "%SRC%" rmdir /s /q "%SRC%"
if exist "%BUILD%" rmdir /s /q "%BUILD%"
if not exist "%WORK%" mkdir "%WORK%"
mkdir "%BUILD%"
"%SYS%\tar.exe" -xf "%DL%\qt-everywhere-opensource-src-5.1.0.zip" -C "%WORK%" || exit /b 1
"%SYS%\tar.exe" -xf "%DL%\qt-overlay.zip" -C "%WORK%" || exit /b 1
"%SYS%\tar.exe" -xf "%DL%\qt-toradex-wince7.zip" -C "%WORK%" --strip-components 1 || exit /b 1
powershell -NoProfile -Command "$f='%WORK%\build-scripts\qmake.conf'; (Get-Content $f) -replace '^(QMAKE_LIBS\s*=).*','$1 corelibc.lib coredll.lib uuid.lib xlock.lib' | Set-Content $f -Encoding ASCII" || exit /b 1

echo == configure
cd /d "%SRC%"
call "%WORK%\build-scripts\1.setup-mkspec.bat" <nul || exit /b 1
cd /d "%BUILD%"
call "%SRC%\configure.bat" -opensource -confirm-license -xplatform %SPEC% -release -prefix "%PREFIX%" -nomake examples -nomake tests -nomake tools -opengl es2 -qt-zlib -qt-libpng -qt-libjpeg -qt-freetype -no-accessibility -no-openssl -no-dbus -no-audio-backend -no-qml-debug || exit /b 1
call "%WORK%\build-scripts\4.copy-missing-sources.bat" <nul
rem V8's generator does not create its own output folder
mkdir "%BUILD%\qtjsbackend\src\v8\generated-release" 2>nul
echo done> "%BUILD%\configured.txt"

:build
cd /d "%BUILD%"
for %%m in (qtbase qtjsbackend qtdeclarative qtquickcontrols) do (
  echo == build %%m
  nmake /nologo module-%%m || exit /b 1
)
for %%m in (qtbase qtjsbackend qtdeclarative qtquickcontrols) do (
  echo == install %%m
  nmake /nologo module-%%m-install_subtargets || exit /b 1
)
echo QT_OK
