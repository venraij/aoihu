#include <QDir>
#include <QGuiApplication>
#include <QQmlContext>
#include <QQmlEngine>
#include <QQuickView>
#include <QStringList>
#include <QTimer>
#include <QUrl>

#include "DeviceLog.h"
#include "HmiShellBridge.h"
#include "ShellQmlObjects.h"
#include "SpaApplicationViewer.h"
#include "FileBrowserModel.h"
#include "UsbExporter.h"
#include "HttpServer.h"

// Sensus file-browser / export-to-USB utility (the custom-app research route).
// Builds with qmake + nmake (VS2008, Qt 5.1.1 CE7-ARM). See docs/apps/sensus-app-sdk.md.
//
// This is a tool, not a media surface: it browses the IHU filesystem with a
// QDir-backed model, exports selected files to a USB stick, and runs a small
// HTTP file server for laptop access. Everything is logged to \Temp so the log
// answers the open research questions (which volumes exist, where the stick
// mounts, whether it is writable, whether the HTTP server binds) even when the
// UI or the network is unavailable.

int main(int argc, char *argv[])
{
    DeviceLog::initialize();
    DeviceLog::write("BOOT", "FileExport main entered");
    DeviceLog::installQtMessageHandler();

    QGuiApplication app(argc, argv);

    QQuickView view;
    view.setResizeMode(QQuickView::SizeRootObjectToView);
    registerHmiEnumsQmlTypes();
    registerSpaApplicationViewerQmlType();

    const QString appDir = DeviceLog::appDirPath();
    if (!appDir.isEmpty()) {
        QDir::setCurrent(appDir);
        view.engine()->addImportPath(appDir);
    }

    // The file-export toolkit, exposed to QML as context properties.
    FileBrowserModel browser;
    UsbExporter exporter;
    HttpServer server;

    QQmlContext *ctx = view.rootContext();
    ctx->setContextProperty("fileBrowser", &browser);
    ctx->setContextProperty("usbExporter", &exporter);
    ctx->setContextProperty("httpServer", &server);

    // Log the environment so \Temp\FileExport.log answers the crux questions.
    DeviceLog::writeQString("BOOT", QString::fromLatin1("appDir=") + appDir);
    DeviceLog::writeQString("BOOT", QString::fromLatin1("drives=")
                         + browser.drives().join(QLatin1String(" ")));
    exporter.detectUsb();

    HmiShellBridge shell(&view);
    shell.initialize();
    shell.exposeToQml();

    view.setSource(QUrl::fromLocalFile(DeviceLog::appFilePath("qml/main.qml")));
    view.show();

    // Ask the shell for the fullscreen surface (HMI layout state 4).
    QTimer::singleShot(300, &shell, SLOT(requestFullscreenView()));
    QTimer::singleShot(1000, &shell, SLOT(requestFullscreenView()));

    // Start the HTTP file server (network browser). Reachability from a laptop
    // depends on the inbound-TCP enablement step (currently silent); binding is
    // logged either way.
    QTimer::singleShot(1500, &server, SLOT(startDefault()));

    return app.exec();
}