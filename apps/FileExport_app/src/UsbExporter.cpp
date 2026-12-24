#include "UsbExporter.h"

#include "DeviceLog.h"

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
: QObject(parent)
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
    if (!in.open(QIODevice::ReadOnly))
        return false;
    QFile out(dest);
    if (!out.open(QIODevice::WriteOnly | QIODevice::Truncate)) {
        in.close();
        return false;
    }
    const qint64 chunk = 1 << 16;
    bool ok = true;
    while (!in.atEnd()) {
        const QByteArray buf = in.read(chunk);
        if (buf.isEmpty())
            break;
        if (out.write(buf) != buf.size()) {
            ok = false;
            break;
        }
    }
    in.close();
    out.flush();
    out.close();
    return ok;
}

QString UsbExporter::uniqueDest(const QString &base, const QString &name)
{
    const QString dest = base + name;
    if (!QFile::exists(dest))
        return dest;
    const QFileInfo fi(name);
    const QString stem = fi.completeBaseName();
    const QString suffix = fi.suffix();
    int n = 1;
    QString cand;
    do {
        cand = stem + QLatin1String("_") + QString::number(n)
             + (suffix.isEmpty() ? QString() : QLatin1String(".") + suffix);
        cand = base + cand;
        ++n;
    } while (QFile::exists(cand) && n < 1000);
    return cand;
}

void UsbExporter::exportFiles(const QStringList &paths, const QString &targetDir)
{
    QDir target(targetDir);
    if (!target.exists()) {
        m_lastResult = QString::fromLatin1("target does not exist: ") + targetDir;
        emit lastResultChanged();
        DeviceLog::writeQString("EXPORT", m_lastResult);
        return;
    }
    QString base = targetDir;
    if (!base.endsWith(QLatin1Char('\\')))
        base += QLatin1Char('\\');

    int ok = 0, fail = 0;
    for (int i = 0; i < paths.size(); ++i) {
        const QString src = paths.at(i);
        const QFileInfo fi(src);
        const QString dest = uniqueDest(base, fi.fileName());
        if (copyFile(src, dest)) {
            ++ok;
            DeviceLog::writeQString("EXPORT",
                QString::fromLatin1("OK ") + src + QString::fromLatin1(" -> ") + dest);
        } else {
            ++fail;
            DeviceLog::writeQString("EXPORT", QString::fromLatin1("FAIL ") + src);
        }
    }
    m_lastResult = QString::fromLatin1("exported %1 file(s), %2 failed -> %3")
                       .arg(ok).arg(fail).arg(targetDir);
    emit lastResultChanged();
    DeviceLog::writeQString("EXPORT", m_lastResult);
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