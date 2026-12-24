#pragma once

#include <QByteArray>
#include <QObject>
#include <QString>
#include <QTcpServer>
#include <QTcpSocket>

// Minimal HTTP/1.0 file server so a laptop on the same WiFi can browse and pull
// IHU files through a browser. Exposed to QML as "httpServer".
// NOTE: reachability from the laptop depends on the inbound-TCP enablement step
// (the unit is currently TCP-silent across 1-65535); this starts regardless and
// logs, so a silent unit still tells us the server bound.
class HttpServer : public QObject
{
    Q_OBJECT
    Q_PROPERTY(int port READ port NOTIFY portChanged)
    Q_PROPERTY(bool running READ running NOTIFY runningChanged)
    Q_PROPERTY(QString root READ root NOTIFY rootChanged)

public:
    explicit HttpServer(QObject *parent = 0);
    ~HttpServer();

    int port() const { return m_port; }
    bool running() const;
    QString root() const { return m_root; }

    Q_INVOKABLE void start(int port);
    Q_INVOKABLE void stop();
    Q_INVOKABLE void setRoot(const QString &path);
    Q_INVOKABLE void startDefault();

signals:
    void portChanged();
    void runningChanged();
    void rootChanged();

private slots:
    void onNewConnection();
    void onReadyRead();

private:
    void processRequest();
    static QString htmlEscape(const QString &s);

    QTcpServer *m_server;
    QTcpSocket *m_client;
    QByteArray m_buffer;
    QString m_root;
    int m_port;
};