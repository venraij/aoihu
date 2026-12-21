using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using Xunit;

namespace SensusUpdate.Tests;

public class BootstrapIdentityTests
{
    // The real benelux bootstrap (fetched live) embeds exactly these five 24-hex ids,
    // ~50 bytes apart in .rdata; position 2 (0-based) is the region's vehicle map package,
    // exactly as sensus_update.py::extract_package_ids documents.
    private static readonly string[] BENELUX =
    {
        "51f95bbbef91100514870060", // partner(app-runtime)
        "52d4e92eef91100e689f9d22", // partner(vehicle/ui)
        "54d0c8ef9bafa209404b32cd", // vehicle map package (benelux)
        "54e3d4aeef911002344f2b5f", // ui package
        "54e40ff89bafa20b9035c67e", // app-runtime package
    };

    // Build a byte array shaped like a bootstrap's id block: UTF-16LE strings separated
    // by null terminators, wrapped in non-hex junk, all even-length so the step-2 scan stays aligned.
    private static byte[] BootstrapBlock(string[] ids)
    {
        var bytes = new List<byte>();
        bytes.AddRange(Encoding.Unicode.GetBytes("GARBAGE_PREFIX"));
        bytes.AddRange(new byte[] { 0, 0 });
        foreach (var id in ids)
        {
            bytes.AddRange(Encoding.Unicode.GetBytes(id));
            bytes.AddRange(new byte[] { 0, 0 });
        }
        return bytes.ToArray();
    }

    [Fact]
    public void maps_the_five_ids_to_the_fixed_layout()
    {
        var ids = BootstrapIdentity.From(BootstrapBlock(BENELUX));
        Assert.NotNull(ids);
        Assert.Equal("51f95bbbef91100514870060", ids!.AppRuntimePartnerId);
        Assert.Equal("52d4e92eef91100e689f9d22", ids!.VehiclePartnerId);
        Assert.Equal("54d0c8ef9bafa209404b32cd", ids!.VehiclePackageId);
        Assert.Equal("54e3d4aeef911002344f2b5f", ids!.UiPackageId);
        Assert.Equal("54e40ff89bafa20b9035c67e", ids!.AppRuntimePackageId);
    }

    [Fact]
    public void returns_null_when_fewer_than_five_ids_are_present()
        => Assert.Null(BootstrapIdentity.From(BootstrapBlock(BENELUX[..4])));
}
