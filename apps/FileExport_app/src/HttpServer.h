#pragma once

#include <QByteArray>
#include <QFile>
#include <QHash>
#include <QList>
#include <QObject>
#include <QString>
#include <QTcpServer>
#include <QTcpSocket>
#include <QTimer>

// Minimal HTTP/1.0 file server so a laptop on the same WiFi can browse and pull
// IHU files through a browser. Exposed to QML as "httpServer".
// Each socket owns its request buffer and response state; file bodies are
// pumped in bounded chunks rather than read into one large QByteArray.
class HttpServer : public QObject
{
    Q_OBJECT
    Q_PROPERTY(int port READ port NOTIFY portChanged)
    Q_PROPERTY(bool running READ running NOTIFY runningChanged)
    Q_PROPERTY(QString root READ root NOTIFY rootChanged)
    Q_PROPERTY(QString lastError READ lastError NOTIFY lastErrorChanged)
    Q_PROPERTY(int clientCount READ clientCount NOTIFY clientCountChanged)
    Q_PROPERTY(QString lastRequest READ lastRequest NOTIFY lastRequestChanged)

public:
    explicit HttpServer(QObject *parent = 0);
    ~HttpServer();

    int port() const { return m_port; }
    bool running() const;
    QString root() const { return m_root; }
    QString lastError() const { return m_lastError; }
    int clientCount() const { return m_clients.size(); }
    QString lastRequest() const { return m_lastRequest; }

    Q_INVOKABLE bool start(int port);
    Q_INVOKABLE bool startDefault();
    Q_INVOKABLE void stop();
    Q_INVOKABLE void setRoot(const QString &path);

signals:
    void portChanged();
    void runningChanged();
    void rootChanged();
    void lastErrorChanged();
    void clientCountChanged();
    void lastRequestChanged();

private slots:
    void onNewConnection();
    void onReadyRead();
    void onClientDisconnected();
    void pumpResponse();
    void onBytesWritten(qint64);

private:
    struct HttpResponse {
        QFile *file;
        qint64 remaining;
        bool head;
    };

    void processRequest(QTcpSocket *client);
    void cleanupResponse(QTcpSocket *client);
    void writeSimpleResponse(QTcpSocket *client, const QByteArray &header,
                             const QByteArray &body);
    void writeErrorResponse(QTcpSocket *client, int code, const QString &reason);
    bool parseRequest(QTcpSocket *client, QString &method, QString &path, bool &head);
    QByteArray directoryBody(const QString &local, const QString &path, bool &truncated);
    void fileResponse(QTcpSocket *client, const QString &local, bool head);
    static QString htmlEscape(const QString &s);

    QTcpServer *m_server;
    QString m_root;
    int m_port;
    QString m_lastError;
    QString m_lastRequest;
    QList<QTcpSocket *> m_clients;
    QHash<QTcpSocket *, QByteArray> m_buffers;
    QHash<QTimer *, QTcpSocket *> m_pumpClients;
    QHash<QTcpSocket *, HttpResponse *> m_responses;
};
