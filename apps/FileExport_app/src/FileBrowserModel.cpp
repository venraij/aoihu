#include "FileBrowserModel.h"

#include "DeviceLog.h"

#include <QDir>
#include <QFileInfo>

static const qint64 kBytesPerKb = 1024;
static const qint64 kBytesPerMb = 1024 * 1024;

FileBrowserModel::FileBrowserModel(QObject *parent)
: QAbstractListModel(parent)
{
    scanDrives();

    // Start browsing at \HDD3 (the SPA app/data root) when present, else /.
    QString start = QDir::rootPath();
    if (QDir(QString::fromLatin1("\\HDD3")).exists())
        start = QString::fromLatin1("\\HDD3");
    load(start);
}

void FileBrowserModel::scanDrives()
{
    m_drives.clear();

    // QDir::drives() enumerates mounted volumes where the platform supports it.
    const QList<QFileInfo> drv = QDir::drives();
    for (int i = 0; i < drv.size(); ++i) {
        const QString p = drv.at(i).absoluteFilePath();
        if (!m_drives.contains(p))
            m_drives.append(p);
    }

    // Probe candidate WinCE mount points (Storage Manager profile folders).
    // The USB-stick mount folder on the IHU is unobserved (research crux), so we
    // probe a broad set and log which actually exist + are writable.
    static const char *candidates[] = {
        "\\HDD3", "\\HDD2", "\\HDD1", "\\Hard Disk", "\\USBHD", "\\SDMC",
        "\\Storage Card", "\\FlashDisk", "\\Flash", "\\RAM", "\\DiskOnChip",
        "\\Mobile", "\\NAND", "\\SMC", "\\SD", "\\MMC", "\\USB", "\\MSOCF",
    };
    const int n = int(sizeof(candidates) / sizeof(candidates[0]));
    for (int i = 0; i < n; ++i) {
        const QString p = QString::fromLatin1(candidates[i]);
        if (QDir(p).exists() && !m_drives.contains(p))
            m_drives.append(p);
    }

    DeviceLog::writeQString("FS", QString::fromLatin1("drives discovered: ")
                               + m_drives.join(QLatin1String(" ")));
    emit drivesChanged();
}

void FileBrowserModel::load(const QString &path)
{
    QDir dir(path);
    if (!dir.exists()) {
        m_status = QString::fromLatin1("Cannot open: ") + path;
        DeviceLog::writeQString("FS", m_status);
        emit statusChanged();
        return;
    }

    const QFileInfoList entries = dir.entryInfoList(
        QDir::Dirs | QDir::Files | QDir::NoDotAndDotDot,
        QDir::DirsFirst | QDir::Name);

    beginResetModel();
    m_entries.clear();
    m_currentPath = dir.absolutePath();
    for (int i = 0; i < entries.size(); ++i) {
        const QFileInfo &info = entries.at(i);
        FileEntry entry;
        entry.path = info.absoluteFilePath();
        entry.name = info.fileName();
        entry.isDir = info.isDir();
        entry.size = entry.isDir ? 0 : info.size();
        entry.writable = info.isWritable();
        entry.selected = false;
        m_entries.append(entry);
    }
    endResetModel();

    m_status = QString::fromLatin1("Loaded %1 entries").arg(m_entries.size());
    DeviceLog::writeQString("FS", m_status);
    emit currentPathChanged();
    emit statusChanged();
}

void FileBrowserModel::setPath(const QString &path) { load(path); }

void FileBrowserModel::goUp()
{
    QDir dir(m_currentPath);
    if (dir.cdUp())
        load(dir.absolutePath());
}

void FileBrowserModel::enter(const QString &name)
{
    QDir dir(m_currentPath);
    load(dir.absoluteFilePath(name));
}

void FileBrowserModel::refresh() { load(m_currentPath); }

QStringList FileBrowserModel::selectedPaths() const
{
    QStringList out;
    for (int i = 0; i < m_entries.size(); ++i) {
        if (m_entries.at(i).selected && !m_entries.at(i).isDir)
            out.append(m_entries.at(i).path);
    }
    return out;
}

void FileBrowserModel::setSelected(int row, bool selected)
{
    if (row < 0 || row >= m_entries.size())
        return;
    m_entries[row].selected = selected;
    emit dataChanged(index(row, 0), index(row, 0));
}

void FileBrowserModel::clearSelection()
{
    for (int i = 0; i < m_entries.size(); ++i) {
        if (m_entries[i].selected) {
            m_entries[i].selected = false;
            emit dataChanged(index(i, 0), index(i, 0));
        }
    }
}

int FileBrowserModel::rowCount(const QModelIndex &parent) const
{
    if (parent.isValid())
        return 0;
    return m_entries.size();
}

QVariant FileBrowserModel::data(const QModelIndex &index, int role) const
{
    if (!index.isValid() || index.row() < 0 || index.row() >= m_entries.size())
        return QVariant();
    const FileEntry &e = m_entries.at(index.row());
    switch (role) {
    case NameRole:        return e.name;
    case IsDirRole:       return e.isDir;
    case PathRole:        return e.path;
    case SizeRole:        return e.size;
    case SizeTextRole: {
        if (e.isDir)
            return QString();
        if (e.size < kBytesPerKb)
            return QString::number(e.size) + QLatin1String(" B");
        if (e.size < kBytesPerMb)
            return QString::number(e.size / kBytesPerKb) + QLatin1String(" KB");
        return QString::number(e.size / kBytesPerMb) + QLatin1String(" MB");
    }
    case IsWritableRole:  return e.writable;
    case SelectedRole:    return e.selected;
    case Qt::DisplayRole: return e.name;
    default:              return QVariant();
    }
}

QHash<int, QByteArray> FileBrowserModel::roleNames() const
{
    QHash<int, QByteArray> roles;
    roles[NameRole]       = "name";
    roles[IsDirRole]      = "isDir";
    roles[PathRole]       = "path";
    roles[SizeRole]       = "size";
    roles[SizeTextRole]   = "sizeText";
    roles[IsWritableRole] = "isWritable";
    roles[SelectedRole]   = "selected";
    return roles;
}
