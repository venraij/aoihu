@echo off
rem Build the bench stub DLLs, gltest.exe and FileExport.exe with the CE7 ARM compiler.
rem Runs in the build VM; guest.py package pushes the sources and starts it.
rem Output: C:\sensus\emulation\out
setlocal
set "ROOT=C:\sensus\emulation"
set "OUT=%ROOT%\out"
set "OBJ=%ROOT%\obj"
set "QT=C:\Qt5.1\qt-toradex-ce7-arm-5.1.0"
set "SDK=C:\sensus\toradexsdk\Toradex_CE700"
set "VS=C:\Program Files (x86)\Microsoft Visual Studio 9.0"
set "PATH=C:\WINCE700\sdk\bin\i386\arm;C:\WINCE700\sdk\bin\i386;%QT%\bin;%VS%\VC\bin;%VS%\Common7\IDE;%PATH%"
set "INCLUDE=%SDK%\Include\ARMv4I"
set "LIB=%SDK%\Lib\ARMv4I"
if exist "%OUT%" rmdir /s /q "%OUT%"
if exist "%OBJ%" rmdir /s /q "%OBJ%"
mkdir "%OUT%\softgl" "%OBJ%"
cd /d "%OBJ%"

set "CF=/nologo /c /O2 /MT /W3 /Zc:wchar_t- /DUNDER_CE /DWINCE /D_UNICODE /DUNICODE /D_WIN32 /D_WIN32_WCE=0x700 /D_ARMV7_ /Darmv7 /D_ARM_ /DARM /D_M_ARM /D_CRT_SECURE_NO_DEPRECATE /DNDEBUG"
set "LF=/NOLOGO /NODEFAULTLIB:OLDNAMES.LIB /INCREMENTAL:NO /SUBSYSTEM:WINDOWSCE,7.00 /MACHINE:THUMB /SAFESEH:NO corelibc.lib coredll.lib"
rem Both GL drivers: glremote uses the laptop's GPU through glhost (Linux), softgl draws in software.
call :gl glremote egl_client "gles_client platform_ce" "%OUT%" || exit /b 1
link %LF% /OUT:"%OUT%\gltest.exe" gltest.obj libEGL.lib libGLESv2.lib || exit /b 1
call :gl softgl softegl "softgles" "%OUT%\softgl" || exit /b 1
cl %CF% "%ROOT%\stubs\dnsapi\dnsapi.c" || exit /b 1
link %LF% /DLL /DEF:"%ROOT%\stubs\dnsapi\dnsapi.def" /OUT:"%OUT%\dnsapi.dll" /IMPLIB:dnsapi.lib dnsapi.obj || exit /b 1

cl %CF% /EHsc /DNOMINMAX /DQT_NO_ACCESSIBILITY /DQT_NO_DEBUG /DQT_CORE_LIB /Darmv4i /D__arm__ /I"C:\sensus\sensus-sdk\include\reconstructed" /I"%QT%\include" /I"%QT%\include\QtCore" /I"%QT%\mkspecs\wince70-toradex-armv4i-msvc2008" "%ROOT%\stubs\ivi\IVIExtensionStub.cpp" || exit /b 1
link %LF% /DLL /DEF:"%ROOT%\stubs\ivi\IVIExtensionStub.def" /OUT:"%OUT%\IVIExtension.dll" /IMPLIB:IVIExtension.lib IVIExtensionStub.obj "%QT%\lib\Qt5Core.lib" || exit /b 1
echo STUBS_OK

rem qmake reads these to find the CE SDK
set "VCInstallDir=%VS%\VC"
set "CE_SDK_DIR=%SDK%"
set "CE_SDK=Toradex_CE700"
set "CE_ARCH=armv4i"
set "SENSUS_SDK=C:\sensus\sensus-sdk\sdk"
cd /d "%ROOT%\FileExport_app\project"
qmake FileExport.pro || exit /b 1
nmake /nologo || exit /b 1
copy /y ..\app\FileExport.exe "%OUT%" >nul || exit /b 1
qmake FileExportTests.pro || exit /b 1
nmake /nologo || exit /b 1
copy /y ..\app\FileExportTests.exe "%OUT%" >nul || exit /b 1
echo BUILD_OK
exit /b 0

:gl
rem name, EGL source, GLES sources, output folder
set "SRCS="
set "OBJS="
for %%f in (%~3) do call :add "%ROOT%\stubs\%1\%%f.cpp" %%f.obj
cl %CF% %SRCS% "%ROOT%\stubs\%1\%2.cpp" "%ROOT%\stubs\tests\gltest.cpp" || exit /b 1
link %LF% /DLL /DEF:"%ROOT%\stubs\%1\libGLESv2.def" /OUT:"%~4\libGLESv2.dll" /IMPLIB:libGLESv2.lib %OBJS% || exit /b 1
link %LF% /DLL /DEF:"%ROOT%\stubs\%1\libEGL.def" /OUT:"%~4\libEGL.dll" /IMPLIB:libEGL.lib %2.obj libGLESv2.lib || exit /b 1
exit /b 0

:add
set "SRCS=%SRCS% %1"
set "OBJS=%OBJS% %2"
exit /b 0
