#include "FirewallManager.h"

#include "DeviceLog.h"

#include <QStringList>

FirewallManager::FirewallManager(QObject *parent)
: QObject(parent), m_process(new QProcess(this))
{
    connect(m_process, SIGNAL(finished(int,QProcess::ExitStatus)),
            this, SLOT(onFirewallFinished(int,QProcess::ExitStatus)));
    connect(m_process, SIGNAL(error(QProcess::ProcessError)),
            this, SLOT(onFirewallError(QProcess::ProcessError)));
}

void FirewallManager::apply(int port)
{
    if (port < 1 || port > 65535) {
        m_status = QString::fromLatin1("firewall: invalid port: ")
            + QString::number(port);
        emit statusChanged();
        DeviceLog::writeQString("FIREWALL", m_status);
        return;
    }
    if (m_process->state() != QProcess::NotRunning) {
        m_status = QLatin1String("firewall: already applying");
        emit statusChanged();
        return;
    }

    m_status = QLatin1String("firewall: applying CeFirewallManager.exe");
    emit statusChanged();
    DeviceLog::writeQString("FIREWALL", m_status);

    QStringList args;
    args << QString::fromLatin1("add")
         << QString::fromLatin1("in")
         << QString::fromLatin1("tcp")
         << QString::fromLatin1("port")
         << QString::number(port)
         << QString::fromLatin1("name")
         << QString::fromLatin1("FileExportHttp");
    m_process->start(QLatin1String("CeFirewallManager.exe"), args);
}

void FirewallManager::onFirewallFinished(int exitCode, QProcess::ExitStatus status)
{
    if (exitCode == 0 && status == QProcess::NormalExit) {
        m_status = QLatin1String("firewall: rule applied");
    } else if (exitCode == (int)0x80320009L) {
        m_status = QLatin1String("firewall: rule already present");
    } else {
        m_status = QString::fromLatin1("firewall: CeFirewallManager.exe failed: ")
            + QString::number(exitCode);
    }
    emit statusChanged();
    DeviceLog::writeQString("FIREWALL", m_status);
}

void FirewallManager::onFirewallError(QProcess::ProcessError error)
{
    if (error == QProcess::FailedToStart) {
        m_status = QLatin1String("firewall: CeFirewallManager.exe not found");
    } else {
        m_status = QString::fromLatin1("firewall: CeFirewallManager.exe failed: ")
            + QString::number((int)error);
    }
    emit statusChanged();
    DeviceLog::writeQString("FIREWALL", m_status);
}