using System;
using System.Collections.Generic;
using System.Text.RegularExpressions;

namespace SensusUpdate;

/// Where region slugs come from for auto-refresh. The delivery CDN is closed (no
/// listing endpoint), so slugs must come from an external channel: the authoritative
/// upstream region table, a scraped Volvo maps page (.../<os>/spa/<slug> links), or a
/// fixed candidate set probed live. Package IDs are always fetched live — never hand-entered.
public static class RegionDiscovery
{
    private static readonly Regex SpaLink = new("/spa/([a-z0-9_]+)", RegexOptions.IgnoreCase);

    // Authoritative upstream region table (MIT): bwesterb/volvo-sensus16-maps. Its
    // builtinRegions rows are {slug, market, packageId, mapName} — the same Volvo channel
    // this tool uses, enumerated for us.
    public const string RegionsGoUrl =
        "https://raw.githubusercontent.com/bwesterb/volvo-sensus16-maps/main/regions.go";

    // Matches a region tuple line: { "<slug>", "<market>", "<24hex pkg>", "<map>" }. The
    // 24-hex in slot 3 keeps it from matching struct/import/comment lines.
    private static readonly Regex GoRegionRow =
        new(@"\{\s*""([a-z0-9_-]+)"",\s*""[^""]*"",\s*""[0-9a-f]{24}"",\s*""[^""]*""\s*\}");

    public static List<string> SlugsFromHtml(string html)
        => Dedupe(m => m.Groups[1].Value.ToLowerInvariant(), SpaLink, html);

    public static List<string> SlugsFromRegionsGo(string regionsGo)
        => Dedupe(m => m.Groups[1].Value, GoRegionRow, regionsGo);

    private static List<string> Dedupe(Func<Match, string> slug, Regex regex, string text)
    {
        var seen = new HashSet<string>();
        var slugs = new List<string>();
        var matches = regex.Matches(text);
        for (var i = 0; i < matches.Count; i++)
        {
            var value = slug(matches[i]);
            if (seen.Add(value))
                slugs.Add(value);
        }
        return slugs;
    }

    // Fallback universe when the upstream table is unreachable: Volvo market slugs probed
    // live. Adding a market here is cheap and safe — an unknown slug returns no bootstrap
    // and is reported, not added.
    public static readonly string[] CandidateSlugs =
    [
        "benelux", "europe", "germany", "france", "italy", "great_britain", "unitedkingdom",
        "sweden", "norway", "finland", "denmark", "netherlands", "belgium", "luxembourg",
        "poland", "portugal", "spain", "switzerland", "austria", "russia",
    ];
}
