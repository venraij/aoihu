using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Text.Json.Nodes;
using Xunit;

namespace SensusUpdate.Tests;

public class StateStoreTests
{
    // The whole point of StateStore is cross-tool compatibility: the Python tool
    // (sensus_gui.py: load_state/save_state/state_dir) must read what we write.
    // Record keys are the "packageId|realpath(dest)" resume key; per-record JSON
    // keys are exactly package_id / product / dest / updated / files.
    private const string SampleKey = "54e40ff89bafa20b9035c67e|/tmp/stick";

    [Fact]
    public void loads_the_python_shaped_state()
    {
        var state = StateStore.Load(FixturePath.Resolve("transfers.sample.json"));
        Assert.Equal(new[] { SampleKey }, state.Keys.ToArray());
        var rec = state[SampleKey];
        Assert.Equal("Sensus App Runtime", rec.Product);
        Assert.Equal(12700000L, rec.Files["MapImageSPA.000"].Size);
        Assert.Equal("ok", rec.Files["MapImageSPA.000"].Status);
    }

    [Fact]
    public void save_round_trips_a_mutated_record_and_keeps_the_schema()
    {
        var state = StateStore.Load(FixturePath.Resolve("transfers.sample.json"));
        var target = Path.Combine(Path.GetTempPath(), "transfers-" + Guid.NewGuid() + ".json");
        try
        {
            state[SampleKey].Files["MapImageSPA.000"] =
                state[SampleKey].Files["MapImageSPA.000"] with { Status = "failed" };
            StateStore.Save(state, target);

            var reloaded = StateStore.Load(target);
            Assert.Equal(SampleKey, reloaded.Keys.ToArray()[0]);
            Assert.Equal("failed", reloaded[SampleKey].Files["MapImageSPA.000"].Status);

            var record = JsonNode.Parse(File.ReadAllText(target))!.AsObject()[SampleKey]!.AsObject();
            var keys = record.Select(p => p.Key).ToArray();
            Assert.Equal(new[] { "package_id", "product", "dest", "updated", "files" }, keys);
        }
        finally
        {
            File.Delete(target);
        }
    }

    [Fact]
    public void missing_file_yields_empty_state()
    {
        Assert.Empty(StateStore.Load(Path.Combine(Path.GetTempPath(), "no-such-" + Guid.NewGuid() + ".json")));
    }

    [Fact]
    public void state_dir_honours_xdg_state_home_on_linux()
    {
        if (!OperatingSystem.IsLinux())
            return;
        var home = Path.Combine(Path.GetTempPath(), "xdg-" + Guid.NewGuid());
        Environment.SetEnvironmentVariable("XDG_STATE_HOME", home);
        try
        {
            Assert.Equal(Path.Combine(home, "sensus-update"), StateStore.StateDir());
            Assert.True(Directory.Exists(StateStore.StateDir()));
        }
        finally
        {
            Environment.SetEnvironmentVariable("XDG_STATE_HOME", null);
            Directory.Delete(home, true);
        }
    }
}
