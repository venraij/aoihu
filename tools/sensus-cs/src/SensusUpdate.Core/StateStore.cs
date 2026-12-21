using System;
using System.Collections.Generic;
using System.IO;
using System.Text.Json;
using System.Text.Json.Serialization;

namespace SensusUpdate;

// Resume state shared with the Python tool: a map keyed by "<packageId>|<realpath(dest)>",
// each value carrying package_id / product / dest / updated / files. Field names are
// snake_case to stay byte-compatible with sensus_gui.py's load_state/save_state.
public record FileState(
    [property: JsonPropertyName("size")] long Size,
    [property: JsonPropertyName("status")] string Status);

public record TransferRecord(
    [property: JsonPropertyName("package_id")] string PackageId,
    [property: JsonPropertyName("product")] string Product,
    [property: JsonPropertyName("dest")] string Dest,
    [property: JsonPropertyName("updated")] string Updated,
    [property: JsonPropertyName("files")] Dictionary<string, FileState> Files);

public static class StateStore
{
    private const string AppName = "sensus-update";

    private static readonly JsonSerializerOptions JsonOptions =
        new() { WriteIndented = true };

    /// Verbatim port of sensus_gui.py::state_dir (per-OS base, then sensus-update/,
    /// falling back to the temp dir if the directory cannot be created).
    public static string StateDir()
    {
        string basePath;
        if (OperatingSystem.IsWindows())
            basePath = Environment.GetEnvironmentVariable("LOCALAPPDATA")
                   ?? Path.Combine(Home(), "AppData", "Local");
        else if (OperatingSystem.IsMacOS())
            basePath = Path.Combine(Home(), "Library", "Application Support");
        else
            basePath = Environment.GetEnvironmentVariable("XDG_STATE_HOME")
                   ?? Path.Combine(Home(), ".local", "state");

        var dir = Path.Combine(basePath, AppName);
        try
        {
            Directory.CreateDirectory(dir);
        }
        catch (IOException)
        {
            dir = Path.GetTempPath();
        }
        return dir;
    }

    private static string Home()
        => OperatingSystem.IsWindows()
            ? Environment.GetEnvironmentVariable("USERPROFILE") ?? ""
            : Environment.GetEnvironmentVariable("HOME") ?? "";

    public static string StatePath() => Path.Combine(StateDir(), "transfers.json");

    public static Dictionary<string, TransferRecord> Load(string path)
    {
        try
        {
            return JsonSerializer.Deserialize<Dictionary<string, TransferRecord>>(
                File.ReadAllText(path), JsonOptions) ?? [];
        }
        catch (IOException)          // missing/unreadable file
        {
            return [];
        }
        catch (JsonException)        // malformed file
        {
            return [];
        }
    }

    public static void Save(Dictionary<string, TransferRecord> state, string path)
    {
        var tmp = path + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(state, JsonOptions));
        File.Move(tmp, path, true);   // atomic replace, like os.replace
    }
}
