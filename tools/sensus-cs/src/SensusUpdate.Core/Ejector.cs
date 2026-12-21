using System;
using System.Collections.Generic;
using System.Diagnostics;

namespace SensusUpdate;

/// Best-effort safe-eject of a mounted stick — port of sensus_gui.py::eject_stick.
/// Not unit-tested (it shells out to platform tools); verified by the GUI walkthrough.
public static class Ejector
{
    public static (bool, string) Eject(Stick stick)
    {
        try
        {
            if (OperatingSystem.IsLinux())
            {
                if (!string.IsNullOrEmpty(stick.Dev))
                {
                    Run("udisksctl", ["unmount", "-b", stick.Dev]);
                    var off = Run("udisksctl", ["power-off", "-b", stick.Dev]);
                    if (off.exit == 0)
                        return (true, "stick powered off — safe to remove");
                }
                var r = Run("eject", [stick.Mount]);
                var msg = (r.stdout + r.stderr).Trim();
                return (r.exit == 0, msg.Length > 0 ? msg : "eject issued");
            }
            if (OperatingSystem.IsMacOS())
            {
                var r = Run("diskutil", ["eject", stick.Mount]);
                return (r.exit == 0, (r.stdout + r.stderr).Trim());
            }
            return (false, "Windows: use 'Safely Remove Hardware' in the taskbar, " +
                           "then unplug the stick.");
        }
        catch (Exception e)
        {
            return (false, e.Message);
        }
    }

    private static (int exit, string stdout, string stderr) Run(string fileName, List<string> args)
    {
        var psi = new ProcessStartInfo {
            FileName = fileName, RedirectStandardOutput = true, RedirectStandardError = true,
        };
        foreach (var a in args)
            psi.ArgumentList.Add(a);
        using var p = Process.Start(psi)!;
        var stdout = p.StandardOutput.ReadToEnd();
        var stderr = p.StandardError.ReadToEnd();
        p.WaitForExit();
        return (p.ExitCode, stdout, stderr);
    }
}
