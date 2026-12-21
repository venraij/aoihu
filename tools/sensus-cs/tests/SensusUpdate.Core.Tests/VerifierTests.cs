using System;
using System.IO;
using Xunit;

namespace SensusUpdate.Tests;

public class VerifierTests
{
    // Golden vectors taken from the Python reference (zlib.crc32 / hashlib.md5) —
    // this is the cross-language contract the C# port must satisfy exactly:
    //   zlib.crc32(b'hello world')  = 0D4A1185
    //   md5(b'hello world')         = 5EB63BBBE01EEED093CB22BB8F5ACDC3
    // (both recomputed live before writing this test.)

    [Fact]
    public void crc32_matches_python_zlib_golden_vector()
    {
        Assert.Equal("0D4A1185", Verifier.Crc32Hex("hello world"u8));
    }

    [Fact]
    public void verify_file_accepts_good_file_and_rejects_truncation()
    {
        var dir = Path.Combine(Path.GetTempPath(), "sensus-verifier-" + Guid.NewGuid());
        Directory.CreateDirectory(dir);
        var path = Path.Combine(dir, "CHECKSUM");

        File.WriteAllBytes(path, "hello world"u8);
        var good = new ManifestFile("CHECKSUM", 11, 1 << 20,
                                    "0D4A1185", "5EB63BBBE01EEED093CB22BB8F5ACDC3");
        var verdict = Verifier.VerifyFile(good, path);
        Assert.True(verdict.Ok, verdict.Reason);
        Assert.Equal("ok", verdict.Reason);

        File.Delete(path);
        File.WriteAllBytes(path, "hello worl"u8);   // truncated -> size mismatch
        Assert.False(Verifier.VerifyFile(good, path).Ok);
    }

    [Fact]
    public void verifies_a_multi_chunk_file()
    {
        // chunksize 4 over 10 bytes -> chunks "0123","4567","89"; the 8-hex chain is
        // the three zlib.crc32 values (A6669D7D 4D0CA3EB 0943260C).
        var dir = Path.Combine(Path.GetTempPath(), "sensus-chunks-" + Guid.NewGuid());
        Directory.CreateDirectory(dir);
        var path = Path.Combine(dir, "blob");
        try
        {
            File.WriteAllBytes(path, "0123456789"u8);
            var multi = new ManifestFile("blob", 10, 4, "A6669D7D4D0CA3EB0943260C", "");
            var verdict = Verifier.VerifyFile(multi, path);
            Assert.True(verdict.Ok, verdict.Reason);
        }
        finally
        {
            Directory.Delete(dir, true);
        }
    }
}
