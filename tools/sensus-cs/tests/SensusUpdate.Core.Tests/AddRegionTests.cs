using System;
using System.IO;
using System.Linq;
using System.Text.Json.Nodes;
using Xunit;

namespace SensusUpdate.Tests;

public class AddRegionTests
{
    // The catalog edit must be a JsonNode round-trip: the region object gains exactly
    // the fields sensus_gui.py::_adv_add_region writes (partnerId/packageId/product/
    // coverage/layout/bootstrap{windows,osx}), and every pre-existing key stays put.
    [Fact]
    public void adds_a_region_without_disturbing_anything_else()
    {
        var source = Catalog.DefaultPath();
        var tmp = Path.Combine(Path.GetTempPath(), "packages-add-" + Guid.NewGuid() + ".json");
        File.Copy(source, tmp);
        try
        {
            var before = JsonNode.Parse(File.ReadAllText(source))!;
            var catalog = Catalog.Load(tmp);
            catalog.AddRegion("denmark", "52d4e92eef91100e689f9d22", "54d0c9839bafa209404b32d9",
                "EU_UR150_DK", "DBINFO + zip");

            var after = JsonNode.Parse(File.ReadAllText(tmp))!;

            // new region carries exactly the expected fields
            var region = after["regions"]!["denmark"]!.AsObject();
            Assert.Equal(new[] { "partnerId", "packageId", "product", "coverage", "layout", "bootstrap" },
                         region.Select(kv => kv.Key).ToArray());
            Assert.Equal(new[] { "windows", "osx" }, region["bootstrap"]!.AsObject().Select(kv => kv.Key).ToArray());
            Assert.Equal("Sensus_Update_SPA_Denmark.exe", region["bootstrap"]!["windows"]!.GetValue<string>());

            // pre-existing regions untouched
            Assert.Equal(before["regions"]!["benelux"]!.ToJsonString(),
                         after["regions"]!["benelux"]!.ToJsonString());
            // unrelated top-level keys preserved
            Assert.True(after.AsObject().ContainsKey("_comment"));
        }
        finally
        {
            File.Delete(tmp);
        }
    }
}
