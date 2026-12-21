using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Text;
using Xunit;

namespace SensusUpdate.Tests;

public class RegionDiscoveryTests
{
    [Fact]
    public void extracts_and_dedupes_region_slugs_from_a_maps_page()
    {
        var html = """
            <a href="https://sensusupdate.volvocars.com/windows/spa/benelux">Benelux</a>
            <a href="https://sensusupdate.volvocars.com/windows/spa/france">France</a>
            <a href="https://sensusupdate.volvocars.com/mac/spa/france">France (mac)</a>
            <a href="https://example.com/spa/germany">DE</a>
            """;
        Assert.Equal(new[] { "benelux", "france", "germany" }, RegionDiscovery.SlugsFromHtml(html));
    }

    [Fact]
    public void builds_the_bootstrap_url_from_host_os_and_slug()
        => Assert.Equal("https://h.example/windows/spa/benelux",
            CatalogRefresher.BootstrapUrl("https://h.example", "windows", "benelux"));

    [Fact]
    public void parses_region_slugs_from_the_upstream_regions_go_table()
    {
        // A slice of the real bwesterb/volvo-sensus16-maps regions.go tuple rows (real
        // package ids). The parser keys on the {slug, market, 24-hex, map} shape, so
        // the type/import/comment lines are ignored.
        var go = """
            type regionInfo struct { Name string }
            var builtinRegions = []regionInfo{
                // Africa & Middle East
                {"africa-and-middle-east", "Africa & Middle East", "546a11ca9bafa20bbc69e9d4", "AFME_901"},
                {"arabia", "Africa & Middle East", "54d34ac2ef91100688842f94", "AFME_UR197_AE-BH-KW-SA"},
                {"lebanon", "Africa & Middle East", "54d34b1def91100688842f96", "AFME_UR198_LB"},
            }
            """;
        Assert.Equal(new[] { "africa-and-middle-east", "arabia", "lebanon" },
            RegionDiscovery.SlugsFromRegionsGo(go));
    }

    [Fact]
    public void returns_no_slugs_when_the_upstream_table_does_not_match()
        // Guards the silent-no-op case: if upstream reformats, parsing yields 0 and the
        // caller falls back to candidates instead of reporting a bogus "0 added".
        => Assert.Empty(RegionDiscovery.SlugsFromRegionsGo("package main\n// no tuples here"));
}

public class CatalogRefresherTests
{
    private static byte[] BootstrapBlock(params string[] ids)
    {
        var bytes = new List<byte>();
        bytes.AddRange(Encoding.Unicode.GetBytes("GARBAGE_PREFIX"));
        bytes.AddRange(new byte[] { 0, 0 });
        foreach (var id in ids)
        {
            bytes.AddRange(Encoding.Unicode.GetBytes(id));
            bytes.AddRange(new byte[] { 0, 0 });
        }
        return bytes.ToArray();
    }

    // A bootstrap carrying the real benelux vehicle id, and one carrying a brand-new
    // italy vehicle id (54d0cc169bafa209404b32d5, seen live but absent from our catalog).
    private static readonly string[] BENELUX_BLOCK =
        { "51f95bbbef91100514870060", "52d4e92eef91100e689f9d22", "54d0c8ef9bafa209404b32cd",
          "54e3d4aeef911002344f2b5f", "54e40ff89bafa20b9035c67e" };
    private static readonly string[] ITALY_BLOCK =
        { "51f95bbbef91100514870060", "52d4e92eef91100e689f9d22", "54d0cc169bafa209404b32d5",
          "54e3d4aeef911002344f2b5f", "54e40ff89bafa20b9035c67e" };
    // A distinct, not-yet-cataloged vehicle id so "france" can be added cleanly.
    private static readonly string[] FRANCE_BLOCK =
        { "51f95bbbef91100514870060", "52d4e92eef91100e689f9d22", "aaaaaaaaaaaaaaaaaaaaaaaa",
          "54e3d4aeef911002344f2b5f", "54e40ff89bafa20b9035c67e" };
    private const string ItalyVehicleId = "54d0cc169bafa209404b32d5";

    [Fact]
    public void refreshes_adds_new_regions_skips_known_and_reports_misses()
    {
        var temp = Path.Combine(Path.GetTempPath(), "sensus-refresh-" + Guid.NewGuid());
        File.Copy(FixturePath.Resolve("packages.sample.json"), temp);
        try
        {
            var catalog = Catalog.Load(temp);

            Func<string, byte[]?> fetchBootstrap = (url) =>
            {
                if (url.EndsWith("/benelux")) return BootstrapBlock(BENELUX_BLOCK);
                if (url.EndsWith("/italy")) return BootstrapBlock(ITALY_BLOCK);
                return null;                       // unknown region -> 404
            };
            Func<string, PackageInfo> fetchManifest = (packageId) =>
                new PackageInfo { Name = "EU_UR157_IT",
                    Files = new List<ManifestFile> { new("MapImageSPA.zip", 10, 10, "0D4A1185", "") } };

            var refresher = new CatalogRefresher(fetchBootstrap, fetchManifest);
            var outcomes = refresher.Refresh(catalog, new[] { "benelux", "italy", "atlantis" });

            Assert.Equal("already-present", outcomes.Single(o => o.Slug == "benelux").Status);
            Assert.Equal("added", outcomes.Single(o => o.Slug == "italy").Status);
            Assert.Equal("not-found", outcomes.Single(o => o.Slug == "atlantis").Status);

            var saved = Catalog.Load(temp);
            var italy = saved.Regions().Single(r => r.Slug == "italy");
            Assert.Equal("54d0cc169bafa209404b32d5", italy.PackageId);
            Assert.Equal("52d4e92eef91100e689f9d22", italy.PartnerId);
            // benelux must be untouched by the refresh.
            Assert.NotNull(saved.Regions().Single(r => r.Slug == "benelux"));
        }
        finally
        {
            File.Delete(temp);
        }
    }

    [Fact]
    public void a_failing_manifest_becomes_an_error_and_does_not_abort_the_run()
    {
        var temp = Path.Combine(Path.GetTempPath(), "sensus-refresh-" + Guid.NewGuid());
        File.Copy(FixturePath.Resolve("packages.sample.json"), temp);
        try
        {
            var catalog = Catalog.Load(temp);
            Func<string, byte[]?> fetchBootstrap = (url) =>
                url.EndsWith("/italy") ? BootstrapBlock(ITALY_BLOCK)
                : url.EndsWith("/france") ? BootstrapBlock(FRANCE_BLOCK)
                : null;
            Func<string, PackageInfo> fetchManifest = (packageId) =>
                packageId == ItalyVehicleId
                    ? throw new HttpRequestException("simulated 403 manifest")   // bad region first…
                    : new PackageInfo { Name = "EU_UR158_FR",                     // …good region after
                        Files = new List<ManifestFile> { new("MapImageSPA.zip", 10, 10, "0D4A1185", "") } };

            var refresher = new CatalogRefresher(fetchBootstrap, fetchManifest);
            var outcomes = refresher.Refresh(catalog, new[] { "italy", "france" });

            Assert.Equal("error", outcomes.Single(o => o.Slug == "italy").Status);
            Assert.Equal("added", outcomes.Single(o => o.Slug == "france").Status);   // loop kept going

            var saved = Catalog.Load(temp);
            Assert.Contains(saved.Regions(), r => r.Slug == "france");
            Assert.DoesNotContain(saved.Regions(), r => r.Slug == "italy");            // no junk written
        }
        finally
        {
            File.Delete(temp);
        }
    }

    [Fact]
    public void has_errors_only_counts_real_failures()
    {
        var outcomes = new List<RefreshOutcome>
        {
            new("a", "added", ""), new("b", "not-found", ""), new("c", "already-present", ""),
        };
        Assert.False(CatalogRefresher.HasErrors(outcomes));   // absent regions are not failures

        outcomes.Add(new RefreshOutcome("d", "error", "boom"));
        Assert.True(CatalogRefresher.HasErrors(outcomes));
    }
}
