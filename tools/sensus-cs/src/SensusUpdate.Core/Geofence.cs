using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Text.Json;
using System.Text.Json.Nodes;

namespace SensusUpdate;

public record GeofenceVerdict(bool? Allowed, string Detail);

/// Evaluates a package's geofence gate. Evaluate is the pure decision; StatusAsync
/// supplies "your country" from the geo endpoint. Unlike the Python reference we
/// do NOT re-fetch current.xml here — the resolved PackageInfo already carries Policy
/// + CountryCodes (one fewer HTTP round trip; same inputs).
public static class Geofence
{
    public static GeofenceVerdict Evaluate(string policy, List<string> countryCodes, string yourCountry)
    {
        var normalizedPolicy = policy.ToLowerInvariant();
        var countries = countryCodes
            .Select(c => c.Trim().ToUpperInvariant())
            .OrderBy(c => c)
            .ToList();

        if (normalizedPolicy.Length == 0 || normalizedPolicy == "none" || countries.Count == 0)
            return new GeofenceVerdict(true,
                $"policy={(normalizedPolicy.Length == 0 ? "None" : normalizedPolicy)}, no country restrictions");

        var you = yourCountry.Trim().ToUpperInvariant();
        if (normalizedPolicy == "blacklist")
            return new GeofenceVerdict(!countries.Contains(you),
                $"policy=Blacklist, you={you}, excluded={PyListRepr(countries)}");
        if (normalizedPolicy == "whitelist")
            return new GeofenceVerdict(countries.Contains(you),
                $"policy=Whitelist (inferred), you={you}, allowed={PyListRepr(countries)}");
        return new GeofenceVerdict(null, $"unknown policy '{normalizedPolicy}'");
    }

    /// Fetches the caller's country and evaluates the resolved package against it.
    public static GeofenceVerdict StatusAsync(PackageInfo pkg)
    {
        string country;
        try
        {
            var geo = JsonNode.Parse(Http.FetchGeolocationJson());
            country = (geo?["country_code"]?.GetValue<string>() ?? "").ToUpperInvariant();
        }
        catch (OperationCanceledException e)   // Http.GetBytes CTS timeout (TaskCanceledException)
        {
            return new GeofenceVerdict(null,
                $"geolocation endpoint unreachable ({e.Message}); policy={pkg.Policy.ToLowerInvariant()}");
        }
        catch (HttpRequestException e)
        {
            return new GeofenceVerdict(null,
                $"geolocation endpoint unreachable ({e.Message}); policy={pkg.Policy.ToLowerInvariant()}");
        }
        catch (JsonException e)
        {
            return new GeofenceVerdict(null,
                $"geolocation endpoint unreachable ({e.Message}); policy={pkg.Policy.ToLowerInvariant()}");
        }
        return Evaluate(pkg.Policy, pkg.CountryCodes, country);
    }

    private static string PyListRepr(List<string> values)
        => "[" + string.Join(", ", values.Select(v => $"'{v}'")) + "]";
}
