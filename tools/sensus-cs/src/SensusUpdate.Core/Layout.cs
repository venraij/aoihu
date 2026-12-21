using System.Collections.Generic;
using System.Linq;

namespace SensusUpdate;

/// Human-readable stick layout from a package's file names — port of
/// sensus_update.py::layout_type.
public static class Layout
{
    public static string Type(List<ManifestFile> files)
    {
        var names = files.Select(f => f.Path);
        if (names.Any(n => n.StartsWith("MelcoMapUpdateMain")))
            return "raw split image (Melco MUD: descriptor + CHECKSUM + N x part)";
        if (names.Any(n => n.EndsWith(".zip")))
            return names.Any(n => n.Contains("_of_")) ? "split zips (+ DBINFO)" : "single zip (+ DBINFO)";
        return "unknown";
    }
}
