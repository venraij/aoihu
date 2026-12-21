using System;
using System.Linq;
using Xunit;

namespace SensusUpdate.Tests;

public class CatalogTests
{
    // The resolver must be testable offline: it takes a manifest fetcher, so the
    // 4 resolution routes (region slug / product, shared name, raw 24-hex id, saved
    // XML path) can be exercised against the real packages.json with a canned fetch.
    private static Func<string, PackageInfo> CannedFetch() =>
        (id) => new PackageInfo { PackageId = id, Name = "CANNED-" + id };

    [Fact]
    public void default_catalog_exposes_regions_and_shared_packages()
    {
        var catalog = Catalog.LoadDefault();
        Assert.Contains("benelux", catalog.Regions().Select(r => r.Slug));
        Assert.Contains("europe", catalog.Regions().Select(r => r.Slug));
        Assert.Contains("app-runtime", catalog.Shared().Select(s => s.Name));
        Assert.Contains("sensusupdate.volvocars.com", catalog.BootstrapHost());
    }

    [Fact]
    public void env_override_wins_for_catalog_path()
    {
        var path = FixturePath.Resolve("packages.sample.json");
        Environment.SetEnvironmentVariable("SENSUS_UPDATE_CATALOG", path);
        try
        {
            Assert.Equal(path, Catalog.DefaultPath());
        }
        finally
        {
            Environment.SetEnvironmentVariable("SENSUS_UPDATE_CATALOG", null);
        }
    }

    [Fact]
    public void resolves_region_slug_by_name_and_by_product()
    {
        var catalog = Catalog.LoadDefault();
        var fetch = CannedFetch();
        var (byName, labelName) = PackageResolver.Resolve("benelux", catalog, fetch);
        Assert.Equal("benelux (EU_UR146_BE-LU-NL)", labelName);
        Assert.Equal("54d0c8ef9bafa209404b32cd", byName.PackageId);   // region's vehicle package id

        var (byProduct, _) = PackageResolver.Resolve("EU_UR146_BE-LU-NL", catalog, fetch);
        Assert.Equal("54d0c8ef9bafa209404b32cd", byProduct.PackageId);
    }

    [Fact]
    public void resolves_shared_name_and_raw_hex_id()
    {
        var catalog = Catalog.LoadDefault();
        var fetch = CannedFetch();
        var (_, label) = PackageResolver.Resolve("app-runtime", catalog, fetch);
        Assert.Equal("app-runtime (shared)", label);

        var (byHex, hexLabel) = PackageResolver.Resolve("54e40ff89bafa20b9035c67e", catalog, fetch);
        Assert.Equal("54e40ff89bafa20b9035c67e", byHex.PackageId);
        Assert.Equal("54e40ff89bafa20b9035c67e", hexLabel);
    }

    [Fact]
    public void resolves_a_saved_manifest_xml_path()
    {
        var catalog = Catalog.LoadDefault();
        var (pkg, label) = PackageResolver.Resolve(FixturePath.Resolve("current.sample.xml"),
                                                  catalog, CannedFetch());
        Assert.Equal("54e40ff89bafa20b9035c67e", pkg.PackageId);
        Assert.Equal("current.sample.xml", label);
    }

    [Fact]
    public void unknown_spec_raises() =>
        Assert.Throws<UnknownPackageException>(
            () => PackageResolver.Resolve("not-a-region", Catalog.LoadDefault(), CannedFetch()));
}
