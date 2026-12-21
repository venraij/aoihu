using System;
using System.Linq;
using System.IO;

namespace SensusUpdate;

public sealed class UnknownPackageException : Exception
{
    public UnknownPackageException(string spec)
        : base($"unknown package '{spec}' (try: list)") { }
}

/// Turns a user-supplied spec into a resolved PackageInfo + display label. The
/// manifest fetcher is injected so resolution is testable without network access.
/// Port of sensus_update.py::resolve_package (guard clause instead of sys.exit).
public static class PackageResolver
{
    public static (PackageInfo, string) Resolve(
        string spec, Catalog catalog, Func<string, PackageInfo> fetch)
    {
        if (File.Exists(spec))
            return (Manifest.Parse(Manifest.LoadFromBytes(File.ReadAllBytes(spec))), Path.GetFileName(spec));

        if (spec.Length == 24 && spec.All(Uri.IsHexDigit))
            return (fetch(spec), spec);

        var lower = spec.ToLowerInvariant();
        foreach (var region in catalog.Regions())
        {
            if (region.Slug == lower || region.Product.ToLowerInvariant() == lower)
                return (fetch(region.PackageId), $"{region.Slug} ({region.Product})");
        }
        foreach (var shared in catalog.Shared())
        {
            if (shared.Name == lower)
                return (fetch(shared.PackageId), $"{shared.Name} (shared)");
        }
        throw new UnknownPackageException(spec);
    }
}
