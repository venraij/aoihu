using System;
using System.Collections.Generic;
using System.Linq;

namespace SensusUpdate;

public record RefreshOutcome(string Slug, string Status, string Detail, string VehiclePackageId = "");

/// Auto-refreshes the catalog: for each region slug, fetch that region's official bootstrap
/// EXE, extract its five embedded package ids, and add a region entry whose package ids are
/// always current (the ids and manifest are fetched live; only the slug universe is fixed).
/// Discovery network access is injected so the merge/skip logic is offline-testable.
public sealed class CatalogRefresher
{
    private readonly Func<string, byte[]?> fetchBootstrap;   // url -> bytes, or null on 404/unreachable
    private readonly Func<string, PackageInfo> fetchManifest; // packageId -> live manifest

    public CatalogRefresher(Func<string, byte[]?> fetchBootstrap, Func<string, PackageInfo> fetchManifest)
    {
        this.fetchBootstrap = fetchBootstrap;
        this.fetchManifest = fetchManifest;
    }

    public static string BootstrapUrl(string host, string os, string slug)
        => $"{host}/{os}/spa/{slug}";

    public List<RefreshOutcome> Refresh(Catalog catalog, IEnumerable<string> slugs)
    {
        var outcomes = new List<RefreshOutcome>();
        foreach (var slug in slugs)
        {
            var key = slug.ToLowerInvariant();
            var bytes = fetchBootstrap(BootstrapUrl(catalog.BootstrapHost(), "windows", key));
            if (bytes is null)
            {
                outcomes.Add(new RefreshOutcome(key, "not-found", "no bootstrap for this slug"));
                continue;
            }

            var ids = BootstrapIdentity.From(bytes);
            if (ids is null)
            {
                outcomes.Add(new RefreshOutcome(key, "error", "bootstrap had fewer than five ids"));
                continue;
            }

            if (HasVehiclePackage(catalog, ids.VehiclePackageId))
            {
                outcomes.Add(new RefreshOutcome(key, "already-present", "", ids.VehiclePackageId));
                continue;
            }

            try
            {
                var pkg = fetchManifest(ids.VehiclePackageId);
                catalog.AddRegion(key, ids.VehiclePartnerId, ids.VehiclePackageId,
                    pkg.Name, Layout.Type(pkg.Files));
                outcomes.Add(new RefreshOutcome(key, "added", pkg.Name, ids.VehiclePackageId));
            }
            catch (Exception e)
            {
                // one bad region must not abort the whole run (a flaky CDN / missing
                // manifest is expected across 72 slugs); record and continue.
                outcomes.Add(new RefreshOutcome(key, "error",
                    $"manifest failed: {e.Message}", ids.VehiclePackageId));
            }
        }
        return outcomes;
    }

    /// True if any region hit a real failure (manifest/parse error). "not-found" is
    /// expected for candidate slugs and is NOT an error; only genuine failures count, so a
    /// caller can exit non-zero for CI without tripping on absent regions.
    public static bool HasErrors(IEnumerable<RefreshOutcome> outcomes)
        => outcomes.Any(o => o.Status == "error");

    private static bool HasVehiclePackage(Catalog catalog, string vehiclePackageId)
    {
        foreach (var region in catalog.Regions())
            if (region.PackageId == vehiclePackageId)
                return true;
        return false;
    }
}
