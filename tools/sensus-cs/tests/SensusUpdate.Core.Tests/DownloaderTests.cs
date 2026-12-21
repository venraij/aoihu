using System;
using System.Collections.Generic;
using System.IO;
using System.Net;
using System.Text;
using System.Threading;
using Xunit;

namespace SensusUpdate.Tests;

public class DownloaderTests
{
    // Chunked payload, chunksize 4 -> "0123","4567","89". The CRC chain is the
    // three zlib.crc32 values of those chunks (computed from the Python reference):
    // A6669D7D 4D0CA3EB 0943260C.
    private const string Payload = "0123456789";
    private const string Chain = "A6669D7D4D0CA3EB0943260C";

    [Fact]
    public void downloads_in_chunks_with_resume_and_node_failover()
    {
        var rangeStarts = new List<int>();
        var good = StartRangeServer(19711, rangeStarts);
        var bad = StartFailingServer(19712);
        var dest = Path.Combine(Path.GetTempPath(), "sensus-dl-" + Guid.NewGuid());
        Directory.CreateDirectory(Path.Combine(dest, "data"));
        var part = Path.Combine(dest, "data", "blob.part");
        var final = Path.Combine(dest, "data", "blob");

        try
        {
            File.WriteAllText(part, "0123");   // resume: chunk 0 already on disk

            var pkg = new PackageInfo
            {
                PackageId = "54e40ff89bafa20b9035c67e",
                PartnerId = "52d4e92eef91100e689f9d22",
                VersionId = "68a1f2c30e0000d3",
            };
            var nodes = new List<Node> { new Node("127.0.0.1:19712", "/packages/", 1),   // bad first
                                           new Node("127.0.0.1:19711", "/packages/", 1) };  // good second
            var file = new ManifestFile("data/blob", 10, 4, Chain, "");

            var seen = new List<long>();
            Downloader.DownloadFile(pkg, nodes, file, dest, (p, done, total) => seen.Add(done));

            Assert.Equal(Payload, File.ReadAllText(final));
            Assert.False(File.Exists(part));                 // .part moved into place
            Assert.Equal(new List<int> { 4, 8 }, rangeStarts); // resumed, never re-fetched 0
            Assert.Equal(10, seen[^1]);                       // progress reached total
        }
        finally
        {
            good.Stop(); bad.Stop();
        }
    }

    private static HttpListener StartRangeServer(int port, List<int> starts)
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
                    starts.Add(start);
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

    private static HttpListener StartFailingServer(int port)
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
                    ctx.Response.StatusCode = 500;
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
