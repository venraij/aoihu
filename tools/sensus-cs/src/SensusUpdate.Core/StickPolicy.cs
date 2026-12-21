using System.IO;
using System.Linq;

namespace SensusUpdate;

/// Stick-write gating + stock instructions, mirroring sensus_update.py::cmd_usb and its
/// INSTRUCTION_STICK / INSTRUCTION_FOLDER constants. The original Volvo tool NEVER formats the
/// stick: a stick the IHU cannot read must be reformatted by the user (hard block, never written
/// to), a non-empty stick only warns, and the package files are written raw to the stick root.
public static class StickPolicy
{
    /// Shown after a successful write straight onto a stick (cmd_usb's trailing output).
    public const string InstructionStick =
        "Stick ready. Safely remove it, switch on the infotainment system, insert\n" +
        "the stick into the USB port and follow the instructions on the center\n" +
        "display. The in-car upload can take 15 minutes to several hours.";

    /// Shown when the download landed in a folder the user still has to copy to a USB.
    public const string InstructionFolder =
        "Copy the downloaded files to an empty USB with FAT32, exFAT, or NTFS\n" +
        "(version 3.1 or later) format to update the vehicle. Do not copy the\n" +
        "enclosing folder to the USB. When all files have been copied, verify the\n" +
        "download, then safely remove the USB from the computer and insert it\n" +
        "into the USB port in the vehicle.";

    /// A stick the IHU cannot read must be reformatted by the user — never written to.
    /// fstype null = a plain folder, which has no stick gate. Mirrors cmd_usb's hard block.
    public static bool IsIhuReadable(string? fstype)
        => fstype is null || CapacityAdvisor.IHUCompatibleFs.Contains(fstype.ToLowerInvariant());

    /// cmd_usb's block message for a stick the IHU cannot read.
    public static string UnreadableStickMessage(string fstype)
        => $"filesystem '{fstype}' is not FAT32/exFAT/NTFS — the IHU may not read it. " +
           "Reformat the stick (FAT32/exFAT/NTFS) or choose a folder target.";

    /// cmd_usb warns (but does not block) when the stick already holds content. Dotfiles and
    /// lost+found do not count, exactly like the reference's listdir filter.
    public static string? NonEmptyWarning(string path)
    {
        try
        {
            var entries = Directory.EnumerateFileSystemEntries(path)
                .Select(Path.GetFileName)
                .Where(n => n is not null && !n.StartsWith(".") && n != "lost+found")
                .Select(n => n!)
                .ToList();
            if (entries.Count == 0) return null;
            var preview = string.Join(", ", entries.Take(5));
            var ellipsis = entries.Count > 5 ? "…" : "";
            return $"warning: stick is not empty ({entries.Count} top-level entries: " +
                   $"{preview}{ellipsis}). Stock instructions say to use an empty stick.";
        }
        catch
        {
            return null;   // unreadable target — let the write itself surface the real error
        }
    }
}
