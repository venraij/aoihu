using Xunit;

namespace SensusUpdate.Tests;

public class CapacityAdvisorTests
{
    // Grounded in sensus_gui.py::_check_capacity. Order of checks: not enough space
    // (danger) > filesystem IHU cannot read (warn) > below Volvo's recommended size
    // (warn) > plenty (ok). Messages mirror the Python phrasing exactly.
    private const long MB = 1L << 20;
    private const long GB = 1L << 30;
    private const string PathName = "/m";

    [Fact]
    public void blocks_when_package_exceeds_free_space()
    {
        var v = CapacityAdvisor.Evaluate(PathName, 100 * MB, 500 * MB, "vfat", 32);
        Assert.Equal(CapacityLevel.Danger, v.Level);
        Assert.Equal("NOT ENOUGH SPACE: package 500.0 MB > 100.0 MB free on /m", v.Message);
    }

    [Fact]
    public void warns_when_filesystem_is_not_ihu_readable()
    {
        var v = CapacityAdvisor.Evaluate(PathName, 1000 * MB, 10 * MB, "ext4", 32);
        Assert.Equal(CapacityLevel.Warn, v.Level);
        Assert.Equal("/m: filesystem 'ext4' is not FAT32/exFAT/NTFS — the IHU may not read it", v.Message);
    }

    [Fact]
    public void warns_below_volvo_recommended_size()
    {
        var v = CapacityAdvisor.Evaluate(PathName, 5 * GB, 10 * MB, "vfat", 32);
        Assert.Equal(CapacityLevel.Warn, v.Level);
        Assert.Equal("/m: 5.0 GB free — OK, but Volvo recommends a 32 GB stick for this package", v.Message);
    }

    [Fact]
    public void accepts_a_big_enough_compatible_stick()
    {
        var v = CapacityAdvisor.Evaluate(PathName, 100 * GB, 40 * GB, "vfat", 32);
        Assert.Equal(CapacityLevel.Ok, v.Level);
        Assert.Equal("/m: 100.0 GB free — plenty for 40.0 GB", v.Message);
    }

    [Fact]
    public void folder_target_skips_the_filesystem_check()
    {
        Assert.Equal(CapacityLevel.Ok, CapacityAdvisor.Evaluate(PathName, 100 * GB, 40 * GB, null, 32).Level);
    }

    [Fact]
    public void no_package_yields_neutral_free_space_note()
        => Assert.Equal(CapacityLevel.Muted, CapacityAdvisor.Evaluate(PathName, 100 * GB, null, "vfat", 32).Level);

    [Fact]
    public void no_target_yields_neutral_note()
        => Assert.Equal("no target selected", CapacityAdvisor.Evaluate(null, 100 * GB, null, null, 32).Message);

    [Fact]
    public void recommended_size_is_europe_128_otherwise_32()
    {
        Assert.Equal(128, CapacityAdvisor.RecommendedGb("europe"));
        Assert.Equal(32, CapacityAdvisor.RecommendedGb("benelux"));
    }
}
