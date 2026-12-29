# Sensus SDK app project — build with Qt 5.1.1 CE7-ARM qmake + VS2008 (vC9)
# File browser + export-to-USB utility for the SPA Sensus IHU.
# See docs/apps/sensus-app-sdk.md and docs/updates/research-custom-app-vbf-file-export.md.
TEMPLATE = app
TARGET = FileExport
DESTDIR = ../app

CONFIG += qt qml_release sdk_no_debug_info
CONFIG -= debug_and_release

# FileExport supplies its own main.cpp (file browser + USB export + HTTP server);
# exclude the SDK's default SensusSpaAppMain entry point to avoid a duplicate main.
SENSUS_SPA_NO_DEFAULT_MAIN = 1
include($$(SENSUS_SDK)/spa/sensus_spa.pri)

SOURCES += \
    ../src/main.cpp \
    ../src/FileBrowserModel.cpp \
    ../src/UsbExporter.cpp \
    ../src/HttpServer.cpp \
    ../src/FirewallManager.cpp

HEADERS += \
    ../src/FileBrowserModel.h \
    ../src/UsbExporter.h \
    ../src/HttpServer.h \
    ../src/FirewallManager.h