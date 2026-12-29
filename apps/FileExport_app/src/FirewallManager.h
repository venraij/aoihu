#pragma once

#include <QObject>
#include <QProcess>
#include <QString>

// Thin asynchronous wrapper around the public CeFirewallManager.exe utility.
// The utility owns WFP; this class only exposes its status to QML.
class FirewallManager : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QString status READ status NOTIFY statusChanged)

public:
    explicit FirewallManager(QObject *parent = 0);

    QString status() const { return m_status; }
    Q_INVOKABLE void apply(int port);

signals:
    void statusChanged();

private slots:
    void onFirewallFinished(int exitCode, QProcess::ExitStatus status);
    void onFirewallError(QProcess::ProcessError error);

private:
    QProcess *m_process;
    QString m_status;
};