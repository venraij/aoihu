using Xunit;

namespace SensusUpdate.Tests;

public class HumanizerTests
{
    [Theory]
    [InlineData(0L, "0 B")]
    [InlineData(512L, "512 B")]
    [InlineData(1024L, "1.0 KB")]
    [InlineData(1536L, "1.5 KB")]
    [InlineData((1L << 30) + (1L << 29), "1.5 GB")]
    public void Formats_binary_units(long bytes, string expect) =>
        Assert.Equal(expect, Humanizer.BinarySize(bytes));
}
