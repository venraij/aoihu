using System;
using System.IO;
using System.Linq;
using Xunit;

namespace SensusUpdate.Tests;

public class ManifestGroundingTests
{
    // tdd skill: for a parser of real data, also parse the head of a REAL artifact
    // (not only a synthetic fixture) behind a presence guard, asserting the real
    // invariants. This locks the parser against on-disk manifests (utf-16 declaration,
    // child <countryCode> elements, whole 8-hex CRC chains, 32-hex whole-file MD5)
    // and stays green on a clean checkout that lacks the artifact.
    private static string? RealManifest()
    {
        var dir = new FileInfo(typeof(ManifestGroundingTests).Assembly.Location).Directory;
        for (; dir != null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "artifacts", "europe", "manifest_benelux.xml");
            if (File.Exists(candidate))
                return candidate;
        }
        return null;   // absent on a clean checkout -> skip
    }

    [Fact]
    public void parses_the_real_benelux_manifest_to_the_expected_shape()
    {
        var path = RealManifest();
        if (path is null)
            return;

        var pkg = Manifest.Parse(Manifest.LoadFromBytes(File.ReadAllBytes(path)));

        Assert.Equal("54d0c8ef9bafa209404b32cd", pkg.PackageId);
        Assert.Equal("52d4e92eef91100e689f9d22", pkg.PartnerId);
        Assert.Equal("Blacklist", pkg.Policy);
        Assert.Contains("RU", pkg.CountryCodes);
        Assert.Equal(2, pkg.Files.Count);

        foreach (var f in pkg.Files)
        {
            Assert.True(f.Size > 0);
            Assert.True(f.ChunkSize > 0);
            Assert.Equal(0, f.Crc32Chain.Length % 8);          // whole 8-hex CRC32 entries
            if (f.Md5.Length > 0)
                Assert.Equal(32, f.Md5.Length);                // whole-file MD5 hex

            var expectedChunks = (f.Size + f.ChunkSize - 1) / f.ChunkSize;   // ceil
            Assert.Equal(expectedChunks, f.Crc32Chain.Length / 8);
        }
    }
}
