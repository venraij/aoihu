using System.Collections.Generic;
using System.Linq;
using Xunit;

namespace SensusUpdate.Tests;

public class LayoutTests
{
    // Grounded in sensus_update.py::layout_type — stick layout from the file names.
    private static List<ManifestFile> Files(params string[] paths)
        => [.. paths.Select(p => new ManifestFile(p, 0, 0, "", ""))];

    [Fact]
    public void detects_raw_melco_split_image()
        => Assert.Equal("raw split image (Melco MUD: descriptor + CHECKSUM + N x part)",
                        Layout.Type(Files("MelcoMapUpdateMain_SPA.dat", "CHECKSUM", "MapImageSPA.000")));

    [Fact]
    public void detects_split_zips()
        => Assert.Equal("split zips (+ DBINFO)", Layout.Type(Files("DBINFO", "EU_UR142_of_02.zip", "EU_UR142_of_03.zip")));

    [Fact]
    public void detects_single_zip()
        => Assert.Equal("single zip (+ DBINFO)", Layout.Type(Files("DBINFO", "EU_904.zip")));

    [Fact]
    public void unknown_when_no_zip_or_melco()
        => Assert.Equal("unknown", Layout.Type(Files("DBINFO", "payload.bin")));
}
