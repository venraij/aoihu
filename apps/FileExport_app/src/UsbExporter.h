#pragma once

#include <QObject>
#include <QString>
#include <QStringList>

// Copies selected IHU files out to a USB stick (the "export" action) and probes
// which mount points exist + are writable. Exposed to QML as "usbExporter".
// The exact CE7 mount folder for the stick on the IHU is unobserved (research
// crux), so detectUsb() probes a broad candidate set and logs the result; the
// user can override the target from the UI.
class UsbExporter : public QObject
{
    Q_OBJECT
    Q_PROPERTY(QString usbPath READ usbPath NOTIFY usbPathChanged)
    Q_PROPERTY(QString lastResult READ lastResult NOTIFY lastResultChanged)
    Q_PROPERTY(bool busy READ busy NOTIFY busyChanged)
    Q_PROPERTY(int progress READ progress NOTIFY progressChanged)
    Q_PROPERTY(QString targetDir READ targetDir NOTIFY targetDirChanged)

public:
    explicit UsbExporter(QObject *parent = 0);

    QString usbPath() const { return m_usbPath; }
    QString lastResult() const { return m_lastResult; }
    bool busy() const { return m_busy; }
    int progress() const { return m_progress; }
    QString targetDir() const { return m_targetDir; }

    Q_INVOKABLE void detectUsb();
    Q_INVOKABLE QStringList candidateTargets() const;
    Q_INVOKABLE void exportFiles(const QStringList &paths, const QString &targetDir);
    Q_INVOKABLE void testWrite(const QString &targetDir);

public slots:
    void cancelExport();

signals:
    void usbPathChanged();
    void lastResultChanged();
    void targetsChanged();
    void busyChanged();
    void progressChanged();
    void targetDirChanged();

private:
    bool copyFile(const QString &src, const QString &dest);
    static QString uniqueDest(const QString &base, const QString &name);

    QString m_usbPath;
    QString m_lastResult;
    bool m_busy;
    bool m_cancelRequested;
    int m_progress;
    qint64 m_done;
    qint64 m_total;
    QString m_targetDir;
};