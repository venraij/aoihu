using System.IO;
using Xunit;

namespace SensusUpdate.Tests;

public class SticksTests
{
    // Grounded in sensus_gui.py::list_removable's lsblk branch: walk blockdevices,
    // keep those with a mountpoint and (removable OR transport usb).
    [Fact]
    public void parses_exactly_one_stick_from_two_blockdevices()
    {
        var json = File.ReadAllText(FixturePath.Resolve("lsblk.sample.json"));
        var sticks = Sticks.ParseLsblkJson(json);
        Assert.Single(sticks);
        var s = sticks[0];
        Assert.Equal("/run/media/<user>/MAP", s.Mount);
        Assert.Equal("/dev/sda1", s.Dev);
        Assert.Equal("vfat", s.Fstype);
        Assert.Equal("MAP", s.Label);
        Assert.Equal(137211904000L, s.Size);
    }
}
