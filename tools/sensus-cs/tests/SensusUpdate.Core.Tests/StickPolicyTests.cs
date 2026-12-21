using System;
using System.IO;
using Xunit;

namespace SensusUpdate.Tests;

// Grounded in sensus_update.py::cmd_usb + INSTRUCTION_STICK / INSTRUCTION_FOLDER. The stock
// Volvo tool never formats the stick: an unreadable filesystem is a hard block ("reformat it"),
// a non-empty stick only warns, and files are written raw.
public class StickPolicyTests
{
    [Theory]
    [InlineData("vfat", true)]
    [InlineData("exfat", true)]
    [InlineData("ntfs", true)]
    [InlineData("fat32", true)]
    [InlineData("ext4", false)]
    [InlineData(null, true)]   // a folder target has no stick gate
    public void ihu_readability_gates_only_incompatible_filesystems(string? fstype, bool expected)
        => Assert.Equal(expected, StickPolicy.IsIhuReadable(fstype));

    [Fact]
    public void unreadable_message_tells_user_to_reformat()
    {
        var msg = StickPolicy.UnreadableStickMessage("ext4");
        Assert.Contains("ext4", msg);
        Assert.Contains("Reformat", msg);
    }

    [Fact]
    public void instruction_texts_match_the_stock_tool()
    {
        Assert.StartsWith("Stick ready.", StickPolicy.InstructionStick);
        Assert.Contains("15 minutes to several hours", StickPolicy.InstructionStick);
        Assert.Contains("Do not copy the", StickPolicy.InstructionFolder);
        Assert.Contains("enclosing folder", StickPolicy.InstructionFolder);
    }

    [Fact]
    public void empty_directory_has_no_warning()
    {
        var dir = TempDir();
        try { Assert.Null(StickPolicy.NonEmptyWarning(dir)); }
        finally { Directory.Delete(dir, true); }
    }

    [Fact]
    public void populated_directory_warns_with_a_preview()
    {
        var dir = TempDir();
        try
        {
            File.WriteAllText(Path.Combine(dir, "EU_UR146.zip"), "x");
            File.WriteAllText(Path.Combine(dir, "EU_UR146.DBINFO"), "x");
            var w = StickPolicy.NonEmptyWarning(dir);
            Assert.NotNull(w);
            Assert.Contains("not empty", w);
            Assert.Contains("EU_UR146.zip", w);
        }
        finally { Directory.Delete(dir, true); }
    }

    [Fact]
    public void dotfiles_and_lost_found_do_not_count_as_content()
    {
        var dir = TempDir();
        try
        {
            Directory.CreateDirectory(Path.Combine(dir, "lost+found"));
            File.WriteAllText(Path.Combine(dir, ".hidden"), "x");
            Assert.Null(StickPolicy.NonEmptyWarning(dir));
        }
        finally { Directory.Delete(dir, true); }
    }

    private static string TempDir()
    {
        var dir = Path.Combine(Path.GetTempPath(), "sensus-stick-" + Guid.NewGuid());
        Directory.CreateDirectory(dir);
        return dir;
    }
}
