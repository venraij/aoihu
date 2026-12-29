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

    DeviceLog::writeQString("TEST", QString::fromLatin1(
        "FileExportTests: %1 failure(s)").arg(failures));
    return failures ? 1 : 0;
}
