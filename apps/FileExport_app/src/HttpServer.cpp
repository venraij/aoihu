#include "HttpServer.h"

#include "DeviceLog.h"

#include <QDir>
#include <QFileInfo>
#include <QHostAddress>

HttpServer::HttpServer(QObject *parent)
: QObject(parent), m_server(0), m_port(8080)
{
    m_root = QString::fromLatin1("\\HDD3");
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

bool HttpServer::start(int port)
{
    if (port < 1 || port > 65535) {
        m_lastError = QString::fromLatin1("invalid port: %1").arg(port);
        emit lastErrorChanged();
        return false;
    }

    const bool wasRunning = running();
    stop();
    m_port = port;
    emit portChanged();
    if (m_server->listen(QHostAddress::Any, port)) {
        m_lastError.clear();
        emit lastErrorChanged();
        DeviceLog::writeQString("HTTP", QString::fromLatin1("listening on port ")
                             + QString::number(port)
                             + QString::fromLatin1(" root ") + m_root);
        if (wasRunning != running())
            emit runningChanged();
        return true;
    }

    m_lastError = m_server->errorString();
    emit lastErrorChanged();
    DeviceLog::writeQString("HTTP", QString::fromLatin1("listen failed: ")
                         + m_server->errorString());
    if (wasRunning != running())
        emit runningChanged();
    return false;
}

bool HttpServer::startDefault()
{
    return start(8080);
}

void HttpServer::stop()
{
    const bool wasRunning = running();
    const int oldCount = m_clients.size();
    if (m_server && m_server->isListening())
        m_server->close();

    const QList<QTcpSocket *> clients = m_clients;
    for (int i = 0; i < clients.size(); ++i) {
        QTcpSocket *client = clients.at(i);
        cleanupResponse(client);
        m_buffers.remove(client);
        client->abort();
        client->deleteLater();
    }
    m_clients.clear();
    m_buffers.clear();

    const QList<QTcpSocket *> responseClients = m_responses.keys();
    for (int i = 0; i < responseClients.size(); ++i)
        cleanupResponse(responseClients.at(i));

    const QList<QTimer *> timers = m_pumpClients.keys();
    for (int i = 0; i < timers.size(); ++i) {
        QTimer *timer = timers.at(i);
        timer->stop();
        timer->deleteLater();
    }
    m_pumpClients.clear();

    if (oldCount != m_clients.size())
        emit clientCountChanged();
    if (wasRunning != running())
        emit runningChanged();
}

void HttpServer::setRoot(const QString &path)
{
    m_root = path;
    emit rootChanged();
}

void HttpServer::onNewConnection()
{
    QTcpSocket *client = m_server->nextPendingConnection();
    if (!client)
        return;
    m_clients.append(client);
    m_buffers.insert(client, QByteArray());
    connect(client, SIGNAL(readyRead()), this, SLOT(onReadyRead()));
    connect(client, SIGNAL(disconnected()), this, SLOT(onClientDisconnected()));
    connect(client, SIGNAL(bytesWritten(qint64)), this, SLOT(onBytesWritten(qint64)));
    emit clientCountChanged();
}

void HttpServer::onClientDisconnected()
{
    QTcpSocket *client = qobject_cast<QTcpSocket *>(sender());
    if (!client)
        return;
    const int row = m_clients.indexOf(client);
    if (row >= 0)
        m_clients.removeAt(row);
    m_buffers.remove(client);
    cleanupResponse(client);
    client->deleteLater();
    if (row >= 0)
        emit clientCountChanged();
}

void HttpServer::onReadyRead()
{
    QTcpSocket *client = qobject_cast<QTcpSocket *>(sender());
    if (!client || !m_clients.contains(client))
        return;
    QByteArray &buffer = m_buffers[client];
    buffer.append(client->readAll());
    if (buffer.size() > 65536) {
        client->write("HTTP/1.0 431 Request Header Fields Too Large\r\n"
                      "Connection: close\r\n\r\n");
        client->disconnectFromHost();
        m_buffers.remove(client);
        return;
    }
    if (buffer.contains("\r\n\r\n"))
        processRequest(client);
}

QString HttpServer::htmlEscape(const QString &s)
{
    QString o = s;
    o.replace(QLatin1Char('&'), QLatin1String("&amp;"));
    o.replace(QLatin1Char('<'), QLatin1String("&lt;"));
    o.replace(QLatin1Char('>'), QLatin1String("&gt;"));
    return o;
}

bool HttpServer::parseRequest(QTcpSocket *client, QString &method, QString &path, bool &head)
{
    const QByteArray buffer = m_buffers.value(client);
    m_buffers.remove(client);
    if (buffer.isEmpty())
        return false;

    const QString req = QString::fromUtf8(buffer);
    const int lineEnd = req.indexOf(QLatin1String("\r\n"));
    const QString requestLine = (lineEnd > 0) ? req.left(lineEnd) : req;
    m_lastRequest = requestLine;
    emit lastRequestChanged();

    const QStringList parts = requestLine.split(QLatin1Char(' '));
    if (parts.size() < 2)
        return false;
    method = parts.at(0);
    path = parts.size() >= 2 ? parts.at(1) : QLatin1String("/");
    head = method == QLatin1String("HEAD");
    return true;
}

void HttpServer::writeSimpleResponse(QTcpSocket *client, const QByteArray &header,
                                     const QByteArray &body)
{
    if (!client || !m_clients.contains(client))
        return;
    client->write(header);
    if (!body.isEmpty())
        client->write(body);
    client->flush();
    client->disconnectFromHost();
}

QByteArray HttpServer::directoryBody(const QString &local, const QString &path,
                                     bool &truncated)
{
    truncated = false;
    QString html = QString::fromLatin1("<html><head><title>Index of ")
        + htmlEscape(local) + QString::fromLatin1("</title></head><body>");
    html += QString::fromLatin1("<h1>Index of ") + htmlEscape(local) + "</h1><pre>";
    html += "<a href=\"..\">[PARENT]</a>\n";

    QDir dir(local);
    const QFileInfoList list = dir.entryInfoList(
        QDir::Dirs | QDir::Files | QDir::NoDotAndDotDot,
        QDir::DirsFirst | QDir::Name);
    const int count = list.size() > 200 ? 200 : list.size();
    for (int i = 0; i < count; ++i) {
        const QFileInfo &fi = list.at(i);
        QString href = path;
        if (!href.endsWith(QLatin1Char('/')))
            href += QLatin1Char('/');
        href += fi.fileName();
        if (fi.isDir())
            href += QLatin1Char('/');
        html += QString::fromLatin1("<a href=\"") + htmlEscape(href)
            + QString::fromLatin1("\">") + htmlEscape(fi.fileName()) + "</a>";
        if (!fi.isDir())
            html += QString::fromLatin1("  (") + QString::number(fi.size())
                + QString::fromLatin1(" bytes)");
        html += "\n";
    }
    if (list.size() > 200) {
        html += QString::fromLatin1("\n<truncated>200 entries shown; truncated</truncated>\n");
        truncated = true;
    }
    html += "</pre></body></html>";
    return html.toUtf8();
}

void HttpServer::cleanupResponse(QTcpSocket *client)
{
    HttpResponse *response = m_responses.take(client);
    if (response) {
        if (response->file) {
            response->file->close();
            delete response->file;
        }
        delete response;
    }

    QList<QTimer *> timers;
    QHash<QTimer *, QTcpSocket *>::const_iterator it = m_pumpClients.constBegin();
    while (it != m_pumpClients.constEnd()) {
        if (it.value() == client)
            timers.append(it.key());
        ++it;
    }
    for (int i = 0; i < timers.size(); ++i) {
        QTimer *timer = timers.at(i);
        m_pumpClients.remove(timer);
        timer->stop();
        timer->deleteLater();
    }
}

void HttpServer::fileResponse(QTcpSocket *client, const QString &local, bool head)
{
    if (!client || !m_clients.contains(client))
        return;

    QFile *file = new QFile(local);
    if (!file->open(QIODevice::ReadOnly)) {
        m_lastError = QString::fromLatin1("cannot open ") + local;
        emit lastErrorChanged();
        delete file;
        const QByteArray body = QString::fromLatin1(
            "<html><body><h1>404 Not Found</h1><pre>") .toUtf8();
        QByteArray header = "HTTP/1.0 404 Not Found\r\n";
        header += "Content-Type: text/html; charset=utf-8\r\n";
        header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
        header += "Connection: close\r\n\r\n";
        writeSimpleResponse(client, header, body);
        return;
    }

    const qint64 remaining = file->size();
    if (remaining < 0) {
        file->close();
        delete file;
        m_lastError = QString::fromLatin1("cannot determine file size: ") + local;
        emit lastErrorChanged();
        return;
    }

    QByteArray header = "HTTP/1.0 200 OK\r\n";
    header += "Content-Type: application/octet-stream\r\n";
    header += "Content-Length: " + QByteArray::number((qlonglong)remaining) + "\r\n";
    header += "Connection: close\r\n\r\n";

    if (head || remaining == 0) {
        file->close();
        delete file;
        writeSimpleResponse(client, header, QByteArray());
        return;
    }

    HttpResponse *response = new HttpResponse;
    response->file = file;
    response->remaining = remaining;
    response->head = false;
    m_responses.insert(client, response);

    QTimer *timer = new QTimer(this);
    timer->setSingleShot(false);
    connect(timer, SIGNAL(timeout()), this, SLOT(pumpResponse()));
    m_pumpClients.insert(timer, client);

    client->write(header);
    client->flush();
    timer->start(1);
}

void HttpServer::pumpResponse()
{
    QTimer *timer = qobject_cast<QTimer *>(sender());
    if (!timer)
        return;
    QTcpSocket *client = m_pumpClients.value(timer);
    if (!client) {
        timer->stop();
        timer->deleteLater();
        return;
    }
    HttpResponse *response = m_responses.value(client);
    if (!response) {
        cleanupResponse(client);
        return;
    }

    if (client->state() != QAbstractSocket::ConnectedState) {
        cleanupResponse(client);
        const int row = m_clients.indexOf(client);
        if (row >= 0) {
            m_clients.removeAt(row);
            emit clientCountChanged();
        }
        client->deleteLater();
        return;
    }

    if (response->remaining <= 0) {
        response->file->close();
        cleanupResponse(client);
        client->flush();
        client->disconnectFromHost();
        return;
    }

    qint64 amount = response->remaining;
    if (amount > 16384)
        amount = 16384;
    const QByteArray data = response->file->read(amount);
    if (data.isEmpty()) {
        if (response->file->error() != QFile::NoError || response->file->atEnd()) {
            response->file->close();
            cleanupResponse(client);
            client->flush();
            client->disconnectFromHost();
        }
        return;
    }

    const qint64 written = client->write(data);
    if (written != data.size()) {
        response->file->close();
        cleanupResponse(client);
        client->abort();
        return;
    }
    response->remaining -= data.size();

    if (client->bytesToWrite() > 65536)
        timer->stop();
    else
        timer->start(1);

    if (response->remaining <= 0) {
        response->file->close();
        cleanupResponse(client);
        client->flush();
        client->disconnectFromHost();
    }
}

void HttpServer::onBytesWritten(qint64)
{
    QTcpSocket *client = qobject_cast<QTcpSocket *>(sender());
    if (!client || client->bytesToWrite() > 65536)
        return;

    QList<QTimer *> timers;
    QHash<QTimer *, QTcpSocket *>::const_iterator it = m_pumpClients.constBegin();
    while (it != m_pumpClients.constEnd()) {
        if (it.value() == client)
            timers.append(it.key());
        ++it;
    }
    for (int i = 0; i < timers.size(); ++i)
        timers.at(i)->start(1);
}

void HttpServer::processRequest(QTcpSocket *client)
{
    QString method;
    QString path;
    bool head = false;
    if (!parseRequest(client, method, path, head)) {
        const QByteArray body = "<html><body><h1>400 Bad Request</h1></body></html>";
        QByteArray header = "HTTP/1.0 400 Bad Request\r\n";
        header += "Content-Type: text/html; charset=utf-8\r\n";
        header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
        header += "Connection: close\r\n\r\n";
        writeSimpleResponse(client, header, body);
        return;
    }

    if (method != QLatin1String("GET") && method != QLatin1String("HEAD")) {
        const QByteArray body = "<html><body><h1>405 Method Not Allowed</h1></body></html>";
        QByteArray header = "HTTP/1.0 405 Method Not Allowed\r\n";
        header += "Content-Type: text/html; charset=utf-8\r\n";
        header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
        header += "Connection: close\r\n\r\n";
        writeSimpleResponse(client, header, body);
        return;
    }

    const int q = path.indexOf(QLatin1Char('?'));
    if (q >= 0)
        path = path.left(q);
    path.replace(QLatin1String("%20"), QLatin1String(" "));
    if (path.contains(QLatin1String("..")) ||
        path.contains(QLatin1String("%2e%2e"), Qt::CaseInsensitive)) {
        const QByteArray body = "<html><body><h1>404 Not Found</h1></body></html>";
        QByteArray header = "HTTP/1.0 404 Not Found\r\n";
        header += "Content-Type: text/html; charset=utf-8\r\n";
        header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
        header += "Connection: close\r\n\r\n";
        writeSimpleResponse(client, header, body);
        return;
    }

    QString local = m_root;
    if (path != QLatin1String("/") && !path.isEmpty()) {
        QString sub = path;
        while (sub.startsWith(QLatin1Char('/')) || sub.startsWith(QLatin1Char(92)))
            sub.remove(0, 1);
        sub.replace(QLatin1Char('/'), QLatin1Char(92));
        if (!local.endsWith(QLatin1Char(92)))
            local += QLatin1Char(92);
        local += sub;
    }

    const QFileInfo li(local);
    QDir dir(local);
    if (li.exists() && li.isDir()) {
        bool truncated = false;
        const QByteArray body = directoryBody(local, path, truncated);
        QByteArray header = "HTTP/1.0 200 OK\r\n";
        header += "Content-Type: text/html; charset=utf-8\r\n";
        header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
        header += "Connection: close\r\n\r\n";
        writeSimpleResponse(client, header, body);
        DeviceLog::writeQString("HTTP", QString::fromLatin1("served directory ") + path
                             + (truncated ? QString::fromLatin1(" (truncated)") : QString()));
        return;
    }

    if (li.exists() && li.isFile()) {
        fileResponse(client, local, head);
        return;
    }

    const QByteArray body = QString::fromLatin1(
        "<html><body><h1>404 Not Found</h1><pre>").toUtf8();
    QByteArray header = "HTTP/1.0 404 Not Found\r\n";
    header += "Content-Type: text/html; charset=utf-8\r\n";
    header += "Content-Length: " + QByteArray::number(body.size()) + "\r\n";
    header += "Connection: close\r\n\r\n";
    writeSimpleResponse(client, header, body);
    DeviceLog::writeQString("HTTP", QString::fromLatin1("404 ") + path);
}