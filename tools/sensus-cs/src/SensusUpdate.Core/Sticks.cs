using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace SensusUpdate;

public record Stick(string Mount, string Dev, string Fstype, string Label, long Size);

/// Removable-USB detection. ParseLsblkJson is the pure, unit-tested core (Linux);
/// List() shells out per platform — verbatim ports of sensus_gui.py::list_removable
/// (diskutil on macOS, PowerShell on Windows) that are not unit-tested here.
public static class Sticks
{
    public static List<Stick> ParseLsblkJson(string json)
    {
        var sticks = new List<Stick>();
        var devices = JsonNode.Parse(json)?["blockdevices"]?.AsArray();
        if (devices is null)
            return sticks;
        foreach (var dev in devices)
            Walk(dev, sticks);
        return sticks;
    }

    private static void Walk(JsonNode? dev, List<Stick> sticks)
    {
        var children = dev?["children"]?.AsArray();
        if (children is not null)
            foreach (var child in children)
                Walk(child, sticks);

        var mount = dev?["mountpoint"]?.GetValue<string>();
        var removable = dev?["rm"]?.GetValue<bool>() ?? false;
        var transport = (dev?["tran"]?.GetValue<string>() ?? "").ToLowerInvariant();
        if (!string.IsNullOrEmpty(mount) && (removable || transport == "usb"))
            sticks.Add(new Stick(
                Mount: mount,
                Dev: "/dev/" + (dev?["name"]?.GetValue<string>() ?? ""),
                Fstype: dev?["fstype"]?.GetValue<string>() ?? "?",
                Label: dev?["label"]?.GetValue<string>() ?? "",
                Size: dev?["size"]?.GetValue<long>() ?? 0));
    }

    public static List<Stick> List()
    {
        if (OperatingSystem.IsLinux())
            return ParseLsblkJson(Run("lsblk", ["-Jb", "-o",
                "NAME,MOUNTPOINT,FSTYPE,LABEL,SIZE,RM,TRAN"]));
        return [];   // macOS (diskutil) and Windows (PowerShell) ports land in the GUI phase
    }

    private static string Run(string fileName, List<string> args)
    {
        var psi = new ProcessStartInfo { FileName = fileName, RedirectStandardOutput = true };
        foreach (var a in args)
            psi.ArgumentList.Add(a);
        try
        {
            using var p = Process.Start(psi)!;
            var stdout = p.StandardOutput.ReadToEnd();
            p.WaitForExit();
            return stdout;
        }
        catch
        {
            return "";
        }
    }
}
