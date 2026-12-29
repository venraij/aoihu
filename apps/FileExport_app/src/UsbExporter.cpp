#include "UsbExporter.h"

#include "DeviceLog.h"

#include <QCoreApplication>
#include <QDir>
#include <QFile>
#include <QFileInfo>

// Candidate WinCE mount points. The USB-stick folder on the IHU is unobserved,
// so we probe broadly; internal app storage (\HDD3/\HDD2/\Hard Disk) is excluded
// from the "USB" best-guess but still offered as an explicit target.
static const char *kMountCandidates[] = {
    "\\USBHD", "\\Storage Card", "\\SDMC", "\\FlashDisk", "\\Flash",
    "\\MSOCF", "\\USB", "\\MMC", "\\SD", "\\Hard Disk", "\\HDD2", "\\HDD3",
};
static const int kMountCandidateCount =
    int(sizeof(kMountCandidates) / sizeof(kMountCandidates[0]));

UsbExporter::UsbExporter(QObject *parent)
: QObject(parent), m_busy(false), m_cancelRequested(false), m_progress(0),
  m_done(0), m_total(0)
{
}

void UsbExporter::detectUsb()
{
    QStringList found;
    QString guess;
    for (int i = 0; i < kMountCandidateCount; ++i) {
        const QString p = QString::fromLatin1(kMountCandidates[i]);
        QDir dir(p);
        if (!dir.exists())
            continue;
        const bool w = QFileInfo(p).isWritable();
        found << p + QLatin1String(w ? "(w)" : "(ro)");
        if (guess.isEmpty() && p != QLatin1String("\\HDD3")
                             && p != QLatin1String("\\HDD2")
                             && p != QLatin1String("\\Hard Disk"))
            guess = p;
    }
    DeviceLog::writeQString("USB", QString::fromLatin1("mount probe: ")
                             + (found.isEmpty() ? QString(QLatin1String("(none)"))
                                                : found.join(QLatin1String(" "))));
    m_usbPath = guess;
    DeviceLog::writeQString("USB", QString::fromLatin1("best-guess USB mount: ")
                             + (guess.isEmpty() ? QString(QLatin1String("(none)")) : guess));
    emit usbPathChanged();
    emit targetsChanged();
}

QStringList UsbExporter::candidateTargets() const
{
    QStringList out;
    for (int i = 0; i < kMountCandidateCount; ++i) {
        const QString p = QString::fromLatin1(kMountCandidates[i]);
        if (QDir(p).exists())
            out << p;
    }
    if (out.isEmpty())
        out << QDir::rootPath();
    return out;
}

bool UsbExporter::copyFile(const QString &src, const QString &dest)
{
    QFile in(src);
    if (!in.open(QIODevice::ReadOnly)) {
        DeviceLog::writeQString("EXPORT", "open read failed: " + src);
        return false;
    }
    QFile out(dest);
    if (!out.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        in.close();
        DeviceLog::writeQString("EXPORT", "open write failed: " + dest);
        return false;
    }

    const qint64 chunk = 16 * 1024;
    bool ok = true;
    bool cancelled = false;
    while (!in.atEnd()) {
        QCoreApplication::processEvents();
        if (m_cancelRequested) {
            cancelled = true;
            ok = false;
            break;
        }
        const QByteArray buf = in.read(chunk);
        if (buf.isEmpty()) {
            if (in.error() != QFile::NoError) {
                ok = false;
                break;
            }
            break;
        }
        if (out.write(buf) != buf.size() || out.error() != QFile::NoError) {
            ok = false;
            break;
        }
        m_done += buf.size();
        if (m_total > 0) {
            const double fraction = static_cast<double>(m_done) /
                                    static_cast<double>(m_total);
            m_progress = static_cast<int>(fraction * 100.0);
            if (m_progress > 99) m_progress = 99;
            emit progressChanged();
        }
    }
    if (!out.flush() || out.error() != QFile::NoError)
        ok = false;
    in.close();
    out.close();
    if (cancelled || !ok)
        QFile::remove(dest);
    return ok && !cancelled;
}

QString UsbExporter::uniqueDest(const QString &base, const QString &name)
{
    QString normalized = base;
    normalized.replace(QLatin1Char('/'), QLatin1Char('\\'));
    if (!normalized.endsWith(QLatin1Char('\\')))
        normalized += QLatin1Char('\\');

    const QString leaf = QFileInfo(name).fileName();
    if (leaf.isEmpty() || leaf == QLatin1String(".") || leaf == QLatin1String(".."))
        return QString();

    const QString dest = normalized + leaf;
    if (!QFile::exists(dest))
        return dest;

    const QFileInfo fi(leaf);
    const QString stem = fi.completeBaseName();
    const QString suffix = fi.suffix();
    for (int n = 1; n < 1000; ++n) {
        const QString cand = stem + QLatin1String("_") + QString::number(n)
            + (suffix.isEmpty() ? QString() : QLatin1String(".") + suffix);
        const QString candidate = normalized + cand;
        if (!QFile::exists(candidate))
            return candidate;
    }
    return QString();
}

void UsbExporter::exportFiles(const QStringList &paths, const QString &targetDir)
{
    if (m_busy) {
        m_lastResult = QLatin1String("already busy");
        emit lastResultChanged();
        return;
    }
    if (paths.isEmpty()) {
        m_lastResult = QLatin1String("no files selected");
        emit lastResultChanged();
        return;
    }

    QString base = targetDir;
    base.replace(QLatin1Char('/'), QLatin1Char('\\'));
    if (!base.endsWith(QLatin1Char('\\')))
        base += QLatin1Char('\\');
    QDir target(base);
    if (!target.exists()) {
        m_lastResult = QString::fromLatin1("target does not exist: ") + targetDir;
        emit lastResultChanged();
        DeviceLog::writeQString("EXPORT", m_lastResult);
        return;
    }

    m_busy = true;
    m_cancelRequested = false;
    m_done = 0;
    m_total = 0;
    m_progress = 0;
    m_targetDir = targetDir;
    emit busyChanged();
    emit targetDirChanged();
    emit progressChanged();

    QStringList files;
    int fail = 0;
    for (int i = 0; i < paths.size(); ++i) {
        const QString src = paths.at(i);
        const QFileInfo fi(src);
        if (!fi.isFile() || fi.isDir()) {
            ++fail;
            continue;
        }
        m_total += fi.size();
        files << src;
    }

    int ok = 0;
    bool cancelled = false;
    for (int i = 0; i < files.size(); ++i) {
        if (m_cancelRequested) {
            cancelled = true;
            break;
        }
        const QString src = files.at(i);
        const QFileInfo fi(src);
        const QString dest = uniqueDest(base, fi.fileName());
        if (dest.isEmpty() || !copyFile(src, dest)) {
            ++fail;
            DeviceLog::writeQString("EXPORT", "FAIL " + src);
        } else {
            ++ok;
            DeviceLog::writeQString("EXPORT", "OK " + src + " -> " + dest);
        }
        QCoreApplication::processEvents();
        if (m_cancelRequested) {
            cancelled = true;
            break;
        }
    }

    m_busy = false;
    m_progress = cancelled ? 0 : 100;
    if (cancelled) {
        m_lastResult = QLatin1String("export cancelled; partial file removed");
    } else {
        m_lastResult = QString::fromLatin1(
            "exported %1 file(s), %2 failed -> %3").arg(ok).arg(fail).arg(targetDir);
    }
    emit busyChanged();
    emit progressChanged();
    emit lastResultChanged();
    DeviceLog::writeQString("EXPORT", m_lastResult);
}

void UsbExporter::cancelExport()
{
    if (!m_busy) {
        m_lastResult = QLatin1String("no export in progress");
        emit lastResultChanged();
        return;
    }
    m_cancelRequested = true;
    m_lastResult = QLatin1String("cancelling after the current 16 KiB chunk");
    emit lastResultChanged();
}

void UsbExporter::testWrite(const QString &targetDir)
{
    QString base = targetDir;
    if (!base.endsWith(QLatin1Char('\\')))
        base += QLatin1Char('\\');
    const QString probe = base + QLatin1String("_fileexport_write_test.tmp");
    QFile f(probe);
    bool ok = f.open(QIODevice::WriteOnly | QIODevice::Truncate);
    if (ok) {
        ok = (f.write("sensus fileexport write test") > 0);
        f.flush();
        f.close();
    }
    const bool verified = ok && QFile::exists(probe);
    if (verified)
        QFile::remove(probe);
    m_lastResult = QString::fromLatin1("write test %1 to %2")
                       .arg(verified ? QLatin1String("OK") : QLatin1String("FAILED"))
                       .arg(targetDir);
    emit lastResultChanged();
    DeviceLog::writeQString("USB", m_lastResult);
}