# Sensus SDK app project — build with Qt 5.1.1 CE7-ARM qmake + VS2008 (vC9)
# File browser + export-to-USB utility for the SPA Sensus IHU.
# See docs/apps/sensus-app-sdk.md and docs/updates/research-custom-app-vbf-file-export.md.
TEMPLATE = app
TARGET = FileExport
DESTDIR = ../app

CONFIG += qt qml_release sdk_no_debug_info
CONFIG -= debug_and_release

include($$(SENSUS_SDK)/spa/sensus_spa.pri)

SOURCES += \
    ../src/main.cpp \
    ../src/FileBrowserModel.cpp \
    ../src/UsbExporter.cpp \
    ../src/HttpServer.cpp

HEADERS += \
    ../src/FileBrowserModel.h \
    ../src/UsbExporter.h \
    ../src/HttpServer.h