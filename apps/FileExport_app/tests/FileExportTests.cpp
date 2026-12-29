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

    if (test == QLatin1String("httpTwoClients") || test == QLatin1String("all")) {
        HttpServer server;
        server.setRoot(QDir::tempPath());
        server.stop();
        const bool started = server.start(18080);
        expect(started && server.running(), "httpStart");
        QTcpSocket first;
        QTcpSocket second;
        first.connectToHost(QHostAddress::LocalHost, 18080);
        second.connectToHost(QHostAddress::LocalHost, 18080);
        pump(200);
        expect(first.state() == QAbstractSocket::ConnectedState &&
               second.state() == QAbstractSocket::ConnectedState &&
               server.clientCount() == 2,
               "httpTwoClients");
        QByteArray response;
        first.write("GET /missing HTTP/1.0\r\n\r\n");
        for (int i = 0; i < 200 && !response.contains("404 Not Found"); ++i) {
            pump(10);
            response += first.readAll();
        }
        expect(response.contains("404 Not Found"), "httpMissingFile");
        first.abort();
        second.abort();
        server.stop();
    }

    if (test == QLatin1String("httpLargeFile") || test == QLatin1String("all")) {
        const QString src = QDir::tempPath() + QLatin1String("/fileexport-large.bin");
        QFile file(src);
        if (file.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            const QByteArray chunk(16384, 'x');
            for (int i = 0; i < 128; ++i)
                file.write(chunk);
            file.close();
        }
        HttpServer server;
        server.setRoot(QDir::tempPath());
        server.stop();
        const bool started = server.start(18081);
        expect(started && server.running(), "httpLargeStart");
        QTcpSocket client;
        client.connectToHost(QHostAddress::LocalHost, 18081);
        pump(200);
        QByteArray response;
        client.write("GET /fileexport-large.bin HTTP/1.0\r\n\r\n");
        bool ok = false;
        for (int i = 0; i < 400 && !ok; ++i) {
            pump(10);
            response += client.readAll();
            const int end = response.indexOf("\r\n\r\n");
            if (end >= 0) {
                const QByteArray headers = response.left(end);
                const QByteArray body = response.mid(end + 4);
                ok = headers.contains("Content-Length: 2097152") &&
                     body.size() == 2097152;
            }
        }
        expect(ok, "httpLargeFile");
        client.abort();
        server.stop();
    }

    if (test == QLatin1String("sizeTextUnits") || test == QLatin1String("all")) {
        const QString fixtureDir = QDir::tempPath()
            + QLatin1String("/fileexport-size-fixtures");
        QDir().mkpath(fixtureDir);

        QFile a(fixtureDir + QLatin1String("/a-512.bin"));
        if (a.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            a.write(QByteArray(512, 'x'));
            a.close();
        }
        QFile b(fixtureDir + QLatin1String("/b-2048.bin"));
        if (b.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            b.write(QByteArray(2048, 'x'));
            b.close();
        }
        QFile c(fixtureDir + QLatin1String("/c-2mb.bin"));
        if (c.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
            const QByteArray chunk(16384, 'x');
            for (int i = 0; i < 128; ++i)
                c.write(chunk);
            c.close();
        }

        FileBrowserModel browser;
        browser.setPath(fixtureDir);
        const char *expected[] = { "512 B", "2 KB", "2 MB" };
        const char *names[] = { "sizeText512", "sizeText2048", "sizeText2mb" };
        for (int row = 0; row < 3; ++row) {
            const QVariant value = browser.data(
                browser.index(row, 0), FileBrowserModel::SizeTextRole);
            expect(value.toString() == QLatin1String(expected[row]), names[row]);
        }
    }

    DeviceLog::writeQString("TEST", QString::fromLatin1(
        "FileExportTests: %1 failure(s)").arg(failures));
    return failures ? 1 : 0;
}
