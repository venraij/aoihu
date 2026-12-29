#pragma once

#include <QAbstractListModel>
#include <QDir>
#include <QFileInfo>
#include <QString>
#include <QStringList>
#include <QVariant>

struct FileEntry {
    QString path;
    QString name;
    bool    isDir;
    qint64  size;
    bool    writable;
    bool    selected;
    FileEntry() : isDir(false), size(0), writable(false), selected(false) {}
};

// QDir-backed directory browser for the Sensus file-export utility.
// Exposed to QML as the context property "fileBrowser" (set in main.cpp).
// Qt 5.1 QML cannot enumerate the filesystem itself, so this C++ model is the
// browser backend; every enumeration is logged to \Temp so the log answers the
// open questions (which volumes exist, where the stick mounts, writability).
class FileBrowserModel : public QAbstractListModel
{
    Q_OBJECT
    Q_PROPERTY(QString currentPath READ currentPath NOTIFY currentPathChanged)
    Q_PROPERTY(QStringList drives READ drives NOTIFY drivesChanged)
    Q_PROPERTY(QString status READ status NOTIFY statusChanged)

public:
    enum Roles {
        NameRole = Qt::UserRole + 1,
        IsDirRole,
        PathRole,
        SizeRole,
        SizeTextRole,
        IsWritableRole,
        SelectedRole
    };

    explicit FileBrowserModel(QObject *parent = 0);

    QString currentPath() const { return m_currentPath; }
    QStringList drives() const { return m_drives; }
    QString status() const { return m_status; }

    Q_INVOKABLE void setPath(const QString &path);
    Q_INVOKABLE void goUp();
    Q_INVOKABLE void enter(const QString &name);
    Q_INVOKABLE void refresh();
    Q_INVOKABLE QStringList selectedPaths() const;
    Q_INVOKABLE void setSelected(int row, bool selected);
    Q_INVOKABLE void clearSelection();

    int rowCount(const QModelIndex &parent = QModelIndex()) const;
    QVariant data(const QModelIndex &index, int role = Qt::DisplayRole) const;
    QHash<int, QByteArray> roleNames() const;

signals:
    void currentPathChanged();
    void drivesChanged();
    void statusChanged();

private:
    void load(const QString &path);
    void scanDrives();

    QString m_currentPath;
    QList<FileEntry> m_entries;
    QStringList m_drives;
    QString m_status;
};