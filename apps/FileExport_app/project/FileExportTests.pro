TEMPLATE = app
TARGET = FileExportTests
CONFIG += console qt sdk_no_debug_info
CONFIG -= debug_and_release
SENSUS_SPA_NO_DEFAULT_MAIN = 1
include($$(SENSUS_SDK)/spa/sensus_spa.pri)
QT += core network
INCLUDEPATH += ../src
DESTDIR = ../app
SOURCES += \
    ../tests/FileExportTests.cpp \
    ../src/FileBrowserModel.cpp \
    ../src/UsbExporter.cpp \
    ../src/HttpServer.cpp
HEADERS += \
    ../src/FileBrowserModel.h \
    ../src/UsbExporter.h \
    ../src/HttpServer.h
