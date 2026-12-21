using System.Collections.Generic;

namespace SensusUpdate;

public enum CapacityLevel { Muted, Danger, Warn, Ok };

public record CapacityVerdict(CapacityLevel Level, string Message);

/// The pre-download capacity line. Pure decision table mirroring sensus_gui.py::_check_capacity;
/// the GUI only maps Level -> a PALETTE colour and renders Message.
public static class CapacityAdvisor
{
    // Filesystems the Volvo IHU can read off a stick.
    public static readonly HashSet<string> IHUCompatibleFs =
        ["vfat", "ms-dos fat32", "fat32", "exfat", "ntfs"];

    private static readonly Dictionary<string, int> RecommendedSizes =
        new() { ["europe"] = 128, ["default"] = 32 };

    public static int RecommendedGb(string region)
        => RecommendedSizes.TryGetValue(region, out var gb) ? gb : RecommendedSizes["default"];

    /// path null = no target; totalBytes null = no package resolved;
    /// fstype null = a plain folder (not a removable stick).
    public static CapacityVerdict Evaluate(string? path, long freeBytes, long? totalBytes,
        string? fstype, int recommendedGb)
    {
        if (path is null)
            return new CapacityVerdict(CapacityLevel.Muted, "no target selected");
        if (totalBytes is null)
            return new CapacityVerdict(CapacityLevel.Muted, $"{path}: {Humanizer.BinarySize(freeBytes)} free");

        var total = totalBytes.Value;
        if (total > freeBytes)
            return new CapacityVerdict(CapacityLevel.Danger,
                $"NOT ENOUGH SPACE: package {Humanizer.BinarySize(total)} > " +
                $"{Humanizer.BinarySize(freeBytes)} free on {path}");

        if (fstype is not null && !IHUCompatibleFs.Contains(fstype.ToLowerInvariant()))
            return new CapacityVerdict(CapacityLevel.Warn,
                $"{path}: filesystem '{fstype}' is not FAT32/exFAT/NTFS — the IHU may not read it");

        if (total < (long)recommendedGb * (1L << 30))
            return new CapacityVerdict(CapacityLevel.Warn,
                $"{path}: {Humanizer.BinarySize(freeBytes)} free — OK, but Volvo " +
                $"recommends a {recommendedGb} GB stick for this package");

        return new CapacityVerdict(CapacityLevel.Ok,
            $"{path}: {Humanizer.BinarySize(freeBytes)} free — plenty for " +
            $"{Humanizer.BinarySize(total)}");
    }
}
