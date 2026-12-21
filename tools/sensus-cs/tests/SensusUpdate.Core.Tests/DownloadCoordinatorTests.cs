using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using Xunit;

namespace SensusUpdate.Tests;

public class DownloadCoordinatorTests
{
    // chunksize 4 over "0123456789" -> chunks "0123","4567","89"; chain = their zlib.crc32s.
    private const string Payload = "0123456789";
    private const string Chain = "A6669D7D4D0CA3EB0943260C";

    [Fact]
    public void downloads_verifies_and_records_state_per_file()
    {
        var listener = StartRangeServer(19714);
        var dest = Path.Combine(Path.GetTempPath(), "sensus-coord-" + Guid.NewGuid());
        var statePath = Path.Combine(Path.GetTempPath(), "sensus-state-" + Guid.NewGuid() + ".json");
        Directory.CreateDirectory(dest);
        try
        {
            var pkg = new PackageInfo
            {
                PackageId = "54e40ff89bafa20b9035c67e",
                PartnerId = "52d4e92eef91100e689f9d22",
                VersionId = "68a1f2c30e0000d3",
                Name = "test-pkg",
                Files = new List<ManifestFile> { new("blob", 10, 4, Chain, "") },
            };
            var nodes = new List<Node> { new("127.0.0.1:19714", "/packages/", 1) };

            var completed = new List<(string Path, bool Ok)>();
            DownloadCoordinator.Run(pkg, nodes, dest, statePath,
                onFileDone: (path, ok) => completed.Add((path, ok)));

            Assert.Equal(Payload, File.ReadAllText(Path.Combine(dest, "blob")));
            Assert.Single(completed);
            Assert.Equal("blob", completed[0].Path);
            Assert.True(completed[0].Ok);

            var state = StateStore.Load(statePath);
            var key = $"{pkg.PackageId}|{Path.GetFullPath(dest)}";
            Assert.True(state.ContainsKey(key));
            Assert.Equal("ok", state[key].Files["blob"].Status);
            Assert.Equal(pkg.Name, state[key].Product);
        }
        finally
        {
            listener.Stop();
            if (Directory.Exists(dest)) Directory.Delete(dest, true);
            if (File.Exists(statePath)) File.Delete(statePath);
        }
    }

    private static HttpListener StartRangeServer(int port)
    {
        var listener = new HttpListener();
        listener.Prefixes.Add($"http://127.0.0.1:{port}/");
        listener.Start();
        new Thread(() =>
        {
            while (true)
            {
                try
                {
                    var ctx = listener.GetContext();
                    var (start, end) = ParseRange(ctx.Request.Headers["Range"]);
                    var slice = Encoding.UTF8.GetBytes(Payload.Substring(start, end - start + 1));
                    ctx.Response.StatusCode = 206;
                    ctx.Response.OutputStream.Write(slice);
                    ctx.Response.Close();
                }
                catch { break; }
            }
        }).Start();
        return listener;
    }

    private static (int, int) ParseRange(string? header)
    {
        if (header is null) return (0, Payload.Length - 1);
        var spec = header.Replace("bytes=", "").Split('-');
        return (int.Parse(spec[0]), int.Parse(spec[1]));
    }
}
