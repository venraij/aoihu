using System;
using System.IO;
using System.Net.Http;
using System.Text;
using System.Xml.Linq;

namespace SensusUpdate;

/// The Reloaded "Super Node Delivery" transport: plain HTTP, no auth, stock User-Agent.
/// Manifests are fetched once and parsed via the shared Manifest parser.
public static class Http
{
    public const string ManifestHost = "http://cache.manifests.reloadedtech.com";
    public const string GeoUrl = "http://events.analytics.reloadedtech.com/geo-location";

    private static readonly HttpClient Client = CreateClient();

    private static HttpClient CreateClient()
    {
        var client = new HttpClient(new HttpClientHandler());
        client.DefaultRequestHeaders.UserAgent.ParseAdd("SensusUpdate/1.3.0.9");
        return client;
    }

    public static byte[] GetBytes(string url, int timeoutSeconds = 60)
    {
        var cts = new CancellationTokenSource(TimeSpan.FromSeconds(timeoutSeconds));
        using var resp = Client.GetAsync(url, HttpCompletionOption.ResponseContentRead, cts.Token).Result;
        resp.EnsureSuccessStatusCode();   // a 403/5xx S3 error body must not parse as a valid payload
        return resp.Content.ReadAsByteArrayAsync().Result;
    }

    // Discovery probing: an unknown region slug (or a network error/timeout) -> null, so
    // the refresher can skip it instead of throwing.
    public static byte[]? GetBytesOrNull(string url, int timeoutSeconds = 60)
    {
        try
        {
            var cts = new CancellationTokenSource(TimeSpan.FromSeconds(timeoutSeconds));
            using var resp = Client.GetAsync(url, HttpCompletionOption.ResponseContentRead, cts.Token).Result;
            if (!resp.IsSuccessStatusCode)
                return null;
            return resp.Content.ReadAsByteArrayAsync().Result;
        }
        catch (Exception)   // 404/timeout/unreachable during discovery -> treat as not-found
        {
            return null;
        }
    }

    public static XDocument FetchManifest(string packageId)
    {
        var url = $"{ManifestHost}/manifests/{packageId}/current.xml";
        return Manifest.LoadFromBytes(GetBytes(url));
    }

    public static XDocument FetchNodelist(string partnerId)
    {
        var url = $"{ManifestHost}/nodes/{partnerId}.xml";
        return XDocument.Load(new MemoryStream(GetBytes(url)));
    }

    public static string FetchGeolocationJson(int timeoutSeconds = 15)
        => Encoding.UTF8.GetString(GetBytes(GeoUrl, timeoutSeconds));
}
