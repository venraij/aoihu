using System;
using System.Collections.Generic;
using System.Linq;
using System.Xml.Linq;

namespace SensusUpdate;

public sealed record Node(string Host, string Path, int Weight);

/// CDN node list from the Reloaded "Super Node Delivery" service, and the
/// weighted failover order the downloader tries on chunk errors.
public static class Nodes
{
    private const string DefaultPath = "/packages/";

    public static List<Node> Parse(XDocument doc) =>
        [.. doc.Root!.Elements("NodeInfo").Select(n => new Node(
            Host: n.Element("Host")?.Value ?? "",
            Path: n.Element("Path")?.Value is { Length: > 0 } p ? p : DefaultPath,
            Weight: Math.Max(1, int.TryParse(n.Element("Weight")?.Value, out var w) ? w : 1)))];

    /// Weight-multiplied pool, shuffled for spread, reduced to one entry per host.
    public static List<Node> Pick(List<Node> nodes)
    {
        List<Node> pool = [.. nodes.SelectMany(n => Enumerable.Repeat(n, Math.Max(1, n.Weight)))];
        Shuffle(pool);
        var seen = new HashSet<string>();
        return [.. pool.Where(n => !seen.Contains(n.Host) && seen.Add(n.Host))];
    }

    private static void Shuffle<T>(List<T> list)
    {
        var rng = Random.Shared;
        for (var i = list.Count - 1; i > 0; i--)
        {
            var j = rng.Next(i + 1);
            (list[i], list[j]) = (list[j], list[i]);
        }
    }
}
