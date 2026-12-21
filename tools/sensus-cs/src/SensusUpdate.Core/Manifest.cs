using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text;
using System.Xml.Linq;

namespace SensusUpdate;

/// One file listed in a package manifest: its path on the stick, size, per-chunk
/// size, the concatenated per-chunk CRC32 chain (8-hex uppercase per chunk) and the
/// whole-file MD5 (empty string when the manifest omits it, never null).
public record ManifestFile(string Path, long Size, int ChunkSize, string Crc32Chain, string Md5);

/// The resolved package identity + payload as parsed from a manifest, carried
/// unchanged by the downloader, geofence and GUI layers.
public sealed class PackageInfo
{
    public string PackageId { get; set; } = "";
    public string PartnerId { get; set; } = "";
    public string Name { get; set; } = "";
    public string VersionId { get; set; } = "";
    public string VersionName { get; set; } = "";
    public string Policy { get; set; } = "";              // raw manifest value ("None", "Blacklist", …)
    public List<string> CountryCodes { get; set; } = [];  // uppercased, manifest order preserved
    public List<ManifestFile> Files { get; set; } = [];
}

public static class Manifest
{
    private const int DefaultChunkSize = 1 << 20; // 1 MiB, as the stock tool assumes

    // Bodies commonly declare utf-16 but are UTF-8/ASCII with no BOM (see sensus_dl.py::
    // fetch_manifest); the XML encoding declaration is unreliable, so decode the bytes
    // ourselves (UTF-8 first, then UTF-16) and parse as text (text parsing ignores the
    // byte-encoding declaration).
    public static XDocument LoadFromBytes(byte[] raw)
    {
        try
        {
            return XDocument.Parse(Encoding.UTF8.GetString(raw));
        }
        catch (ArgumentException)          // bytes are not valid UTF-8 -> try UTF-16
        {
            return XDocument.Parse(Encoding.Unicode.GetString(raw));
        }
    }

    public static PackageInfo Parse(XDocument doc)
    {
        var root = doc.Root!;
        var pkg = new PackageInfo
        {
            PackageId = Attr(root, "id"),
            PartnerId = Attr(root, "partnerId"),
            Name = Attr(root, "name"),
        };

        var versions = root.Elements("version").ToList();
        var active = versions.FirstOrDefault(v => Attr(v, "isActive") == "true") ?? versions.FirstOrDefault();
        if (active is not null)
        {
            pkg.VersionId = Attr(active, "id");
            pkg.VersionName = Attr(active, "name");
            var policy = Attr(active, "policy");
            pkg.Policy = policy.Length == 0 ? "None" : policy;
            var codes = active.Element("countryCodes")?.Elements("countryCode");
            if (codes is not null)
                pkg.CountryCodes = [.. codes.Select(c => c.Value.Trim().ToUpperInvariant())];
        }

        foreach (var f in root.Element("files")?.Elements("file").ToList() ?? [])
        {
            var chunksize = Attr(f, "chunksize");
            pkg.Files.Add(new ManifestFile(
                Path: Attr(f, "path"),
                Size: long.Parse(Attr(f, "size")),
                ChunkSize: int.TryParse(chunksize, out var n) ? n : DefaultChunkSize,
                Crc32Chain: (f.Element("checksums")?.Value ?? "").Trim(),
                Md5: (f.Element("md5")?.Value ?? "").Trim()));
        }
        return pkg;
    }

    private static string Attr(XElement el, string name) => el.Attribute(name)?.Value ?? "";
}
