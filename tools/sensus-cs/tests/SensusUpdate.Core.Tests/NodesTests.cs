using System.Collections.Generic;
using System.Linq;
using System.Xml.Linq;
using Xunit;

namespace SensusUpdate.Tests;

public class NodesTests
{
    // Grounded in lab/tools/sensus_dl.py::fetch_nodelist + pick_nodes. Each
    // NodeInfo yields host, path (default "/packages/" when absent) and weight
    // (default 1). pick_nodes expands each node by its weight, shuffles, and
    // keeps one entry per distinct host (order is intentionally random).
    private static XDocument Loaded() => XDocument.Load(FixturePath.Resolve("nodes.sample.xml"));

    [Fact]
    public void parses_each_node_with_defaults_for_missing_fields()
    {
        var nodes = Nodes.Parse(Loaded());
        Assert.Equal(3, nodes.Count);
        Assert.Equal("cdn-a.example", nodes[0].Host);
        Assert.Equal(2, nodes[0].Weight);
        Assert.Equal("/packages/", nodes[1].Path);   // node omits <Path>
        Assert.Equal(1, nodes[1].Weight);            // node omits <Weight>
    }

    [Fact]
    public void pick_yields_one_node_per_host_with_no_duplicates()
    {
        var picked = Nodes.Pick(Nodes.Parse(Loaded()));
        Assert.Equal(2, picked.Count);
        Assert.Equal(new HashSet<string>(["cdn-a.example", "cdn-b.example"]),
                     new HashSet<string>(picked.Select(n => n.Host)));
    }
}
