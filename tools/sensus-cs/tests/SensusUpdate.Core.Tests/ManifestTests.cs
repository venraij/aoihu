using System.Linq;
using System.Xml.Linq;
using Xunit;

namespace SensusUpdate.Tests;

public class ManifestTests
{
    // Grounded in the reference parser lab/tools/sensus_dl.py::parse_manifest and
    // its verify_file docstring: "checksums" is a chain of per-chunk CRC32s (8
    // big-endian hex each, one per chunksize-sized piece); "md5" is whole-file.
    // The active version is the first <version isActive="true">, else the first
    // <version>; geofence policy + countryCodes ride on that active version.

    private static PackageInfo Parsed() =>
        Manifest.Parse(XDocument.Load(FixturePath.Resolve("current.sample.xml")));

    [Fact]
    public void reads_package_identity()
    {
        var pkg = Parsed();
        Assert.Equal("54e40ff89bafa20b9035c67e", pkg.PackageId);
        Assert.Equal("51f95bbbef91100514870060", pkg.PartnerId);
        Assert.Equal("Sensus App Runtime", pkg.Name);
    }

    [Fact]
    public void picks_the_active_version()
    {
        var pkg = Parsed();
        Assert.Equal("68a1f2c30e0000d3", pkg.VersionId);
        Assert.Equal("1560", pkg.VersionName);
    }

    [Fact]
    public void keeps_geofence_policy_raw_and_countries_uppercased_in_order()
    {
        var pkg = Parsed();
        Assert.Equal("Blacklist", pkg.Policy);                  // raw; Geofence lowercases later
        Assert.Equal(new[] { "NL", "BE" }, pkg.CountryCodes);   // insertion order preserved
    }

    [Fact]
    public void parses_every_manifest_file_with_its_checksum_shape()
    {
        var pkg = Parsed();
        Assert.Equal(2, pkg.Files.Count);
        Assert.Equal(64, pkg.Files[0].Crc32Chain.Length);   // 8 chunks
        Assert.Equal("9B71D5A1B40B04F2A6B98D0D4C4C6B4C", pkg.Files[0].Md5);
        Assert.Equal(8, pkg.Files[1].Crc32Chain.Length);    // 1 chunk
        Assert.Equal("", pkg.Files[1].Md5);                 // absent md5 -> empty string, not null
    }
}
