using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.IO.Hashing;

namespace SensusUpdate;

public record VerifyResult(bool Ok, string Reason);

/// Verifies a downloaded file against its manifest entry: size, the per-chunk
/// CRC32 chain, then whole-file MD5 — a direct port of sensus_dl.py::verify_file.
public static class Verifier
{
    public static VerifyResult VerifyFile(ManifestFile file, string path)
    {
        long have;
        try
        {
            have = new FileInfo(path).Length;
        }
        catch (IOException e)
        {
            return new VerifyResult(false, $"cannot stat: {e.Message}");
        }
        if (have != file.Size)
            return new VerifyResult(false, $"size {have} != {file.Size}");

        var chain = file.Crc32Chain.Trim();
        if (chain.Length > 0)
        {
            var buffer = new byte[file.ChunkSize];
            using var fs = File.OpenRead(path);
            var nChunks = chain.Length / 8;   // whole 8-hex entries (Python: len // 8)
            for (var i = 0; i < nChunks; i++)
            {
                var remaining = file.Size - (long)i * file.ChunkSize;
                var toRead = (int)Math.Min(file.ChunkSize, remaining);
                var read = ReadFully(fs, buffer, toRead);
                var want = chain.Substring(i * 8, 8).ToUpperInvariant();
                var got = Crc32Hex(buffer.AsSpan(0, read));
                if (got != want)
                    return new VerifyResult(false, $"chunk {i}: crc32 {got} != {want}");
            }
        }

        if (file.Md5.Length > 0)
        {
            using var fs = File.OpenRead(path);
            var digest = HexUpper(MD5.HashData(fs));
            if (digest != file.Md5.ToUpperInvariant())
                return new VerifyResult(false, "md5 mismatch");
        }
        return new VerifyResult(true, "ok");
    }

    /// zlib-compatible CRC-32 as 8 uppercase hex digits (the manifest's "checksums" unit).
    public static string Crc32Hex(ReadOnlySpan<byte> bytes)
    {
        var value = Crc32.HashToUInt32(bytes);
        return value.ToString("X8");
    }

    private static string HexUpper(byte[] bytes) => string.Concat(bytes.Select(b => b.ToString("X2")));

    // Stream.Read may return short before EOF; fill the requested count exactly.
    private static int ReadFully(Stream stream, byte[] buffer, int count)
    {
        var filled = 0;
        while (filled < count)
        {
            var read = stream.Read(buffer.AsSpan(filled, count - filled));
            if (read == 0)
                break;
            filled += read;
        }
        return filled;
    }
}
