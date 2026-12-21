using System;
using System.Net;
using System.Net.Http;
using System.Text;
using System.Threading;
using Xunit;

namespace SensusUpdate.Tests;

// Grounds Http.GetBytes' status handling: a 403 must raise, never return the S3 <Error>
// body (which would otherwise parse as a valid — but empty — manifest and write junk).
public class HttpTests
{
    private const int Port = 19713;
    private static readonly HttpListener Listener = new();
    private static readonly Thread Loop = new(Serve) { IsBackground = true };

    static HttpTests()
    {
        Listener.Prefixes.Add($"http://127.0.0.1:{Port}/");
        Listener.Start();
        Loop.Start();
    }

    private static void Serve()
    {
        while (true)
        {
            HttpListenerContext ctx;
            try { ctx = Listener.GetContext(); } catch { return; }
            var path = ctx.Request.Url!.AbsolutePath;
            var body = path == "/ok"
                ? Encoding.UTF8.GetBytes("hello")
                : Encoding.UTF8.GetBytes("<Error><Code>AccessDenied</Code></Error>");
            ctx.Response.StatusCode = path == "/ok" ? 200 : 403;
            ctx.Response.OutputStream.Write(body);
            ctx.Response.Close();
        }
    }

    [Fact]
    public void getbytes_returns_the_body_on_success()
        => Assert.Equal("hello", Encoding.UTF8.GetString(Http.GetBytes($"http://127.0.0.1:{Port}/ok")));

    [Fact]
    public void getbytes_throws_on_error_status_so_a_junk_body_is_not_returned()
        => Assert.Throws<HttpRequestException>(() => Http.GetBytes($"http://127.0.0.1:{Port}/gone"));
}
