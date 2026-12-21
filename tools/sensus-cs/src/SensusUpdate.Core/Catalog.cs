using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace SensusUpdate;

public record RegionView(string Slug, string PackageId, string PartnerId, string Product);
public record SharedView(string Name, string PackageId, string PartnerId);

/// The package catalog. The raw JSON tree is kept intact (not projected away) so
/// the add-region edit can round-trip every unknown key; typed views read the parts
/// the app cares about.
public sealed class Catalog
{
    public JsonNode Root { get; set; } = new JsonObject();
    public string CatalogPath { get; } = "";

    public Catalog(JsonNode root, string path)
    {
        Root = root;
        CatalogPath = path;
    }

    public static Catalog LoadDefault() => Load(DefaultPath());

    public static string DefaultPath()
    {
        var overridePath = Environment.GetEnvironmentVariable("SENSUS_UPDATE_CATALOG");
        if (!string.IsNullOrEmpty(overridePath))
            return overridePath;
        return LocateUp("packages.json")
            ?? throw new FileNotFoundException("packages.json not found; set SENSUS_UPDATE_CATALOG");
    }

    public static Catalog Load(string path)
        => new(JsonNode.Parse(File.ReadAllText(path)) ?? new JsonObject(), path);

    public string BootstrapHost() => Str(Root, "bootstrapHost");

    /// Adds a region to the catalog in place, keeping every other key byte-for-byte.
    /// Mirrors the field set sensus_gui.py::_adv_add_region writes.
    public void AddRegion(string slug, string partnerId, string packageId,
        string product, string layout)
    {
        var regions = Root["regions"]?.AsObject() ?? new JsonObject();
        Root["regions"] = regions;
        regions[slug] = new JsonObject
        {
            ["partnerId"] = partnerId,
            ["packageId"] = packageId,
            ["product"] = product,
            ["coverage"] = "",
            ["layout"] = layout,
            ["bootstrap"] = new JsonObject
            {
                ["windows"] = $"Sensus_Update_SPA_{Capitalize(slug)}.exe",
                ["osx"] = null,
            },
        };
        Save();
    }

    private static string Capitalize(string s)
        => s.Length == 0 ? s : s[0].ToString().ToUpperInvariant() + s[1..].ToLowerInvariant();

    public void Save()
    {
        var tmp = CatalogPath + ".tmp";
        File.WriteAllText(tmp, JsonSerializer.Serialize(Root, SaveOptions) + "\n");
        File.Move(tmp, CatalogPath, true);
    }

    private static readonly JsonSerializerOptions SaveOptions = new() { WriteIndented = true };

    public IEnumerable<RegionView> Regions()
    {
        var regions = Root["regions"]?.AsObject();
        if (regions is null)
            return [];
        List<RegionView> views = [
            .. regions.Select(r => new RegionView(
                r.Key, Str(r.Value, "packageId"), Str(r.Value, "partnerId"), Str(r.Value, "product")))
        ];
        return views;
    }

    public IEnumerable<SharedView> Shared()
    {
        var shared = Root["shared"]?.AsObject();
        if (shared is null)
            return [];
        List<SharedView> views = [
            .. shared.Select(s => new SharedView(
                s.Key, Str(s.Value, "packageId"), Str(s.Value, "partnerId")))
        ];
        return views;
    }

    private static string Str(JsonNode? obj, string key)
    {
        var value = obj?[key];
        return value is null ? "" : value.GetValue<string>();
    }

    private static string? LocateUp(string fileName)
    {
        var dir = new FileInfo(typeof(Catalog).Assembly.Location).Directory;
        for (; dir != null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, fileName);
            if (File.Exists(candidate))
                return candidate;
        }
        return null;
    }
}
