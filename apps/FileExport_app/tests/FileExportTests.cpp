#include <QCoreApplication>
#include <QDir>
#include <QEventLoop>
#include <QFile>
#include <QFileInfo>
#include <QHostAddress>
#include <QTimer>
#include <QTcpSocket>
#include "FileBrowserModel.h"
#include "UsbExporter.h"
#include "HttpServer.h"
#include "DeviceLog.h"

static int failures = 0;
static void expect(bool condition, const char *name)
{
    DeviceLog::writeQString("TEST", QString::fromLatin1(name) +
        (condition ? QLatin1String(" PASS") : QLatin1String(" FAIL")));
    if (!condition) ++failures;
}

static void pump(int ms)
{
    QEventLoop loop;
    QTimer::singleShot(ms, &loop, SLOT(quit()));
    loop.exec();
}

int main(int argc, char **argv)
{
    QCoreApplication app(argc, argv);
    DeviceLog::initialize();
    const QString test = argc > 1 ? QString::fromLocal8Bit(argv[1])
                                  : QString::fromLatin1("all");

    if (test == QLatin1String("browserMissingPath") || test == QLatin1String("all")) {
        FileBrowserModel browser;
        const QString valid = QDir::tempPath();
        browser.setPath(valid);
        const QString before = browser.currentPath();
        browser.setPath(valid + QLatin1String("/fileexport-no-such-directory"));
        expect(browser.currentPath() == before &&
           browser.status().contains(QLatin1String("Cannot open")),
           "browserMissingPath");
    }

    if (test == QLatin1String("exportCancel") || test == QLatin1String("all")) {
        const QString src = QDir::tempPath() + QLatin1String("/fileexport-source.bin");
        QFile file(src);
        if (file.open(QIODevice::WriteOnly)) {
            file.write(QByteArray(256 * 1024, 'x'));
            file.close();
        }
        UsbExporter exporter;
        QStringList paths;
        paths << src;
        QTimer::singleShot(0, &exporter, SLOT(cancelExport()));
        exporter.exportFiles(paths, QDir::tempPath());
        pump(200);
        expect(!exporter.busy() && exporter.progress() == 0 &&
               exporter.lastResult().contains(QLatin1String("cancelled")),
               "exportCancel");
    }

    if (test == QLatin1String("exportSuccess") || test == QLatin1String("all")) {
        const QString src = QDir::tempPath() + QLatin1String("/fileexport-source.bin");
        QFile file(src);
        if (file.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            file.write(QByteArray(256 * 1024, 'x'));
            file.close();
        }
        UsbExporter exporter;
        QStringList paths;
        paths << src;
        exporter.exportFiles(paths, QDir::tempPath());
        pump(200);
        expect(!exporter.busy() && exporter.progress() == 100 &&
               exporter.lastResult().contains(QLatin1String("exported 1 file(s), 0 failed")),
               "exportSuccess");
    }

    DeviceLog::writeQString("TEST", QString::fromLatin1(
        "FileExportTests: %1 failure(s)").arg(failures));
    return failures ? 1 : 0;
}
