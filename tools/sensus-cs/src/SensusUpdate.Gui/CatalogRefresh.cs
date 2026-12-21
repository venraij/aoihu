using System;
using System.Linq;
using System.Text;
using SensusUpdate;

namespace SensusUpdate.Gui;

// Headless catalog auto-refresh (env SENSUS_REFRESH=1). Probes region slugs against the
// live Volvo bootstrap channel, extracts the five embedded ids, and adds any region whose
// vehicle package id is not already in the catalog. Package ids and manifests are always
// fetched live — only the slug list is fixed. Used from Main so `dotnet run` can refresh
// without constructing the GTK UI.
public static class CatalogRefresh
{
    public static int RunConsole()
    {
        var catalog = Catalog.LoadDefault();
        Func<string, byte[]?> fetchBootstrap = (url) => Http.GetBytesOrNull(url, 30);
        Func<string, PackageInfo> fetchManifest = (packageId) => Manifest.Parse(Http.FetchManifest(packageId));

        var slugEnv = Environment.GetEnvironmentVariable("SENSUS_REFRESH_SLUGS");
        List<string> slugs;
        if (!string.IsNullOrEmpty(slugEnv))
        {
            slugs = slugEnv.Split(',').Select(s => s.Trim()).ToList();
        }
        else
        {
            var go = Http.GetBytesOrNull(RegionDiscovery.RegionsGoUrl, 30);
            var parsed = go is not null
                ? RegionDiscovery.SlugsFromRegionsGo(Encoding.UTF8.GetString(go))
                : null;
            if (parsed is { Count: > 0 })
            {
                slugs = parsed;
                Console.WriteLine($"slug source: upstream regions.go ({slugs.Count} regions)");
            }
            else
            {
                slugs = RegionDiscovery.CandidateSlugs.ToList();
                Console.WriteLine(go is null
                    ? "slug source: built-in candidates (upstream unreachable)"
                    : "WARNING: upstream regions.go fetched but 0 regions parsed "
                      + "(format changed?) — falling back to built-in candidates");
            }
        }

        if (Environment.GetEnvironmentVariable("SENSUS_REFRESH_DISCOVER_ONLY") == "1")
        {
            var existing = catalog.Regions().Select(r => r.Slug).ToList();
            var notYet = slugs.Where(s => !existing.Contains(s.ToLowerInvariant())).ToList();
            Console.WriteLine($"upstream catalog: {slugs.Count} total, {notYet.Count} not yet in this catalog:");
            foreach (var s in notYet)
                Console.WriteLine($"  new: {s}");
            return 0;
        }

        Console.WriteLine($"refreshing {catalog.CatalogPath} (bootstrap host: {catalog.BootstrapHost()})");

        var refresher = new CatalogRefresher(fetchBootstrap, fetchManifest);
        var outcomes = refresher.Refresh(catalog, slugs);
        foreach (var o in outcomes)
            if (o.Status != "already-present")
                Console.WriteLine($"  {o.Slug,-14} {o.Status,-12} {o.Detail}");

        var added = outcomes.Count(o => o.Status == "added");
        var missing = outcomes.Count(o => o.Status == "not-found");
        var errors = outcomes.Count(o => o.Status == "error");
        Console.WriteLine($"done: {added} added, {missing} not found, {errors} errors "
            + $"({outcomes.Count - added - missing - errors} already present)");

        // Exit non-zero only on real failures (a missing manifest / parse error), so CI can
        // catch a partial run; absent regions ("not-found") are expected and do not fail.
        return CatalogRefresher.HasErrors(outcomes) ? 1 : 0;
    }
}
