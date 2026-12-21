using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace SensusUpdate;

public record ScannedId(int Offset, string Id);

/// Extracts embedded 24-hex package/partner ids from a Sensus Update bootstrap.
/// The ids live in .rdata as UTF-16 little-endian strings — verbatim port of
/// sensus_update.py::extract_package_ids (step 2 over bytes, printable 0x20..0x7E).
public static class BootstrapScanner
{
    private static readonly Regex IdPattern = new("^[0-9a-f]{24}$");

    public static List<ScannedId> ExtractIds(byte[] data)
    {
        var found = new List<ScannedId>();
        var run = new List<char>();
        var start = 0;
        var i = 0;
        var n = data.Length;

        while (i + 1 < n)
        {
            var codePoint = data[i] | (data[i + 1] << 8);
            if (codePoint >= 0x20 && codePoint < 0x7F)
            {
                if (run.Count == 0)
                    start = i;
                run.Add((char)codePoint);
            }
            else
            {
                if (run.Count >= 6)
                {
                    var text = string.Join("", run);
                    if (IdPattern.IsMatch(text))
                        found.Add(new ScannedId(start, text));
                }
                run.Clear();
            }
            i += 2;
        }
        if (run.Count >= 6)
        {
            var text = string.Join("", run);
            if (IdPattern.IsMatch(text))
                found.Add(new ScannedId(start, text));
        }
        return found;
    }
}
