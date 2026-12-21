using Xunit;

namespace SensusUpdate.Tests;

public class GeofenceTests
{
    // Grounded in sensus_update.py::geofence_status. The stock gate lives on the
    // active <version>: policy None -> no restriction; Blacklist -> your country must
    // NOT be listed; Whitelist -> your country MUST be listed (inferred, unobserved);
    // anything else -> could not determine (null).
    [Fact]
    public void no_policy_never_restricts()
        => Assert.True(Geofence.Evaluate("", ["NL"], "NL").Allowed);

    [Fact]
    public void empty_country_list_never_restricts()
        => Assert.True(Geofence.Evaluate("Blacklist", [], "SE").Allowed);

    [Fact]
    public void blacklist_allows_countries_not_excluded()
        => Assert.True(Geofence.Evaluate("Blacklist", ["NO", "SE"], "NL").Allowed);

    [Fact]
    public void blacklist_blocks_excluded_country()
        => Assert.False(Geofence.Evaluate("Blacklist", ["NO", "SE"], "SE").Allowed);

    [Fact]
    public void whitelist_allows_only_listed_country()
        => Assert.False(Geofence.Evaluate("Whitelist", ["NL"], "DE").Allowed);

    [Fact]
    public void whitelist_allows_listed_country()
        => Assert.True(Geofence.Evaluate("Whitelist", ["NL"], "NL").Allowed);

    [Fact]
    public void unknown_policy_is_undetermined()
        => Assert.Null(Geofence.Evaluate("Frobnicate", ["NL"], "DE").Allowed);
}
