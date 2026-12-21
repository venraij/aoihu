using System.Collections.Generic;
using System.Linq;
using System.Text;
using Xunit;

namespace SensusUpdate.Tests;

public class BootstrapScannerTests
{
    // Grounded in sensus_update.py::extract_package_ids: ids sit in .rdata as UTF-16
    // little-endian strings (printable 0x20..0x7E, step 2 over bytes); a run of >=6
    // chars is kept only if it is exactly 24 lowercase hex digits.
    private static byte[] Utf16Le(string s)
    {
        var bytes = new List<byte>();
        foreach (var c in s)
        {
            bytes.Add((byte)c);
            bytes.Add(0);
        }
        return [.. bytes];
    }

    [Fact]
    public void extracts_a_24_hex_id_from_utf16_le_data()
    {
        var id = "52d4e92eef91100e689f9d22";
        byte[] data = [.. new byte[] { 0, 1 }, .. Utf16Le(id), .. new byte[] { 0, 1 }];
        var found = BootstrapScanner.ExtractIds(data);
        Assert.Equal(new[] { id }, found.Select(f => f.Id));
    }

    [Fact]
    public void ignores_runs_that_are_not_exactly_24_hex()
    {
        var tooShort = "52d4e92eef91100e689f9d2";    // 23 hex
        var notHex = "zzzzzzzzzz";                  // 10 printable, not hex
        byte[] data = [.. Utf16Le(tooShort), 0, 1, .. Utf16Le(notHex)];
        Assert.Empty(BootstrapScanner.ExtractIds(data));
    }
}
