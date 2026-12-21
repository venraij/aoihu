using System;
using System.Collections.Generic;
using System.IO;
using System.Net.Http;
using System.Net.Http.Headers;

namespace SensusUpdate;

public sealed class DownloadFailed : Exception
{
    public DownloadFailed(string message) : base(message) { }
}

/// Downloads one manifest file in resumable Range GET chunks, failing over across
/// CDN nodes, then verifies (CRC chain + MD5) and moves it into place — a direct
/// port of sensus_dl.py::download_file.
public static class Downloader
{
    public delegate void ProgressFn(string fileRelativePath, long doneBytes, long totalBytes);

    private const int RangeBufferBytes = 1 << 20; // 1 MiB write buffer

    public static void DownloadFile(PackageInfo pkg, List<Node> nodeOrder, ManifestFile file,
        string destDir, ProgressFn? progress = null)
    {
        var dest = Path.Combine(destDir, file.Path.Replace('/', Path.DirectorySeparatorChar));
        Directory.CreateDirectory(Path.GetDirectoryName(dest)!);
        var part = dest + ".part";
        var pathBase = $"{nodeOrder[0].Path.Trim('/')}/{pkg.PartnerId}/{pkg.PackageId}/{pkg.VersionId}/{file.Path}";

        long have = File.Exists(part) ? new FileInfo(part).Length : 0;
        int nodeIndex = 0;
        while (have < file.Size)
        {
            var end = Math.Min(have + file.ChunkSize, file.Size) - 1;
            var node = nodeOrder[nodeIndex % nodeOrder.Count];
            var url = $"http://{node.Host}/{pathBase}";
            try
            {
                AppendChunk(url, have, end, part, file.Path, file.Size, progress);
                have = new FileInfo(part).Length;
            }
            catch (Exception)   // any chunk failure (network, HTTP, IO) -> retry next CDN node
            {
                if (++nodeIndex > 10 * nodeOrder.Count)
                    throw new DownloadFailed($"gave up on {file.Path}");
                continue; // same offset, next CDN node
            }
        }

        if (have != file.Size)
            throw new DownloadFailed($"{file.Path}: size {have} != {file.Size}");

        var verdict = Verifier.VerifyFile(file, part);
        if (!verdict.Ok)
            throw new DownloadFailed($"{file.Path}: {verdict.Reason} (.part kept)");

        File.Move(part, dest, true);
        progress?.Invoke(file.Path, file.Size, file.Size);
    }

    private static void AppendChunk(string url, long start, long end, string part,
        string fileRelativePath, long totalBytes, ProgressFn? progress)
    {
        using var client = new HttpClient();
        client.DefaultRequestHeaders.UserAgent.ParseAdd("SensusUpdate/1.3.0.9");
        var request = new HttpRequestMessage(HttpMethod.Get, url);
        request.Headers.Range = new RangeHeaderValue(start, end);

        using var resp = client.Send(request, HttpCompletionOption.ResponseHeadersRead);
        resp.EnsureSuccessStatusCode();

        using var fs = new FileStream(part, FileMode.OpenOrCreate, FileAccess.Write);
        fs.Seek(start, SeekOrigin.Begin);
        using var body = resp.Content.ReadAsStream();
        var buffer = new byte[RangeBufferBytes];
        for (int read = body.Read(buffer.AsSpan()); read > 0; read = body.Read(buffer.AsSpan()))
        {
            fs.Write(buffer, 0, read);
            progress?.Invoke(fileRelativePath, fs.Position, totalBytes);
        }
    }
}
