#include "HttpServer.h"

#include "DeviceLog.h"

#include <QDir>
#include <QFile>
#include <QFileInfo>
#include <QHostAddress>

HttpServer::HttpServer(QObject *parent)
: QObject(parent), m_server(0), m_client(0), m_port(8080), m_root(QString::fromLatin1("\\HDD3"))
{
    m_server = new QTcpServer(this);
    connect(m_server, SIGNAL(newConnection()), this, SLOT(onNewConnection()));
}

HttpServer::~HttpServer()
{
    stop();
}

bool HttpServer::running() const
{
    return m_server && m_server->isListening();
}

void HttpServer::start(int port)
{
    if (m_server->isListening())
        m_server->close();
    m_port = port;
    if (m_server->listen(QHostAddress::Any, port)) {
        DeviceLog::writeQString("HTTP", QString::fromLatin1("listening on port ")
                             + QString::number(port)
                             + QString::fromLatin1(" root ") + m_root);
        emit portChanged();
        emit runningChanged();
    } else {
        DeviceLog::writeQString("HTTP", QString::fromLatin1("listen failed: ")
                             + m_server->errorString());
    }
}

void HttpServer::startDefault() { start(8080); }

void HttpServer::stop()
{
    if (m_server && m_server->isListening())
        m_server->close();
    if (m_client) {
        m_client->abort();
        m_client->deleteLater();
        m_client = 0;
    }
    m_buffer.clear();
    emit runningChanged();
}

void HttpServer::setRoot(const QString &path)
{
    m_root = path;
    emit rootChanged();
}

void HttpServer::onNewConnection()
{
    if (m_client) {
        m_client->abort();
        m_client->deleteLater();
        m_client = 0;
    }
    m_client = m_server->nextPendingConnection();
    if (!m_client)
        return;
    m_buffer.clear();
    connect(m_client, SIGNAL(readyRead()), this, SLOT(onReadyRead()));
}

void HttpServer::onReadyRead()
{
    if (!m_client)
        return;
    m_buffer.append(m_client->readAll());
    if (m_buffer.contains("\r\n\r\n") || m_buffer.size() > 65536)
        processRequest();
}

QString HttpServer::htmlEscape(const QString &s)
{
    QString o = s;
    o.replace(QLatin1Char('&'), QLatin1String("&amp;"));
    o.replace(QLatin1Char('<'), QLatin1String("&lt;"));
    o.replace(QLatin1Char('>'), QLatin1String("&gt;"));
    return o;
}

void HttpServer::processRequest()
{
    const QString req = QString::fromUtf8(m_buffer);
    const int lineEnd = req.indexOf(QLatin1String("\r\n"));
    const QString requestLine = (lineEnd > 0) ? req.left(lineEnd) : req;
    const QStringList parts = requestLine.split(QLatin1Char(' '));
    QString path = (parts.size() >= 2) ? parts.at(1) : QLatin1String("/");
    const int q = path.indexOf(QLatin1Char('?'));
    if (q >= 0)
        path = path.left(q);
    path.replace(QLatin1String("%20"), QLatin1String(" "));

    QString local = m_root;
    if (path != QLatin1String("/") && !path.isEmpty()) {
        local = m_root;
        QString sub = path;
        sub.replace(QLatin1Char('/'), QLatin1Char('\\'));
        if (!local.endsWith(QLatin1Char('\\')))
            local += QLatin1Char('\\');
        local += sub;
    }

    QByteArray body;
    QString contentType = QLatin1String("text/html; charset=utf-8");
    const QFileInfo li(local);
    QDir dir(local);
    if (li.exists() && li.isDir()) {
        body += "<html><head><title>Index of " + htmlEscape(local) + "</title></head><body>";
        body += "<h1>Index of " + htmlEscape(local) + "</h1><pre>";
        body += "<a href=\"..\">[PARENT]</a>\n";
        const QFileInfoList list = dir.entryInfoList(
            QDir::Dirs | QDir::Files | QDir::NoDotAndDotDot, QDir::DirsFirst | QDir::Name);
        for (int i = 0; i < list.size(); ++i) {
            const QFileInfo &fi = list.at(i);
            QString href = path;
            if (!href.endsWith(QLatin1Char('/')))
                href += QLatin1Char('/');
            href += fi.fileName();
            if (fi.isDir())
                href += QLatin1Char('/');
            body += "<a href=\"" + htmlEscape(href) + "\">" + htmlEscape(fi.fileName()) + "</a>";
            if (!fi.isDir())
                body += "  (" + QString::number(fi.size()) + " bytes)";
            body += "\n";
        }
        body += "</pre></body></html>";
    } else if (li.exists() && li.isFile()) {
        QFile f(local);
        if (f.open(QIODevice::ReadOnly)) {
            body = f.readAll();
            f.close();
            contentType = QLatin1String("application/octet-stream");
        }
    } else {
        body = (QString("<html><body><h1>404 Not Found</h1><pre>") + htmlEscape(local) + "</pre></body></html>").toUtf8();
    }

    QByteArray header;
    header += "HTTP/1.0 200 OK\r\n";
    header += "Content-Type: " + contentType.toUtf8() + "\r\n";
    header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
    header += "Connection: close\r\n\r\n";

    if (m_client) {
        m_client->write(header);
        m_client->write(body);
        m_client->flush();
        m_client->disconnectFromHost();
    }
    DeviceLog::writeQString("HTTP", QString::fromLatin1("served ") + path
                         + QString::fromLatin1(" (") + QString::number(body.size())
                         + QString::fromLatin1(" bytes)"));
    m_buffer.clear();
}