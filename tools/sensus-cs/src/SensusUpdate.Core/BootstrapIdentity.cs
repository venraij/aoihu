using System;
using System.Linq;

namespace SensusUpdate;

/// The five package/partner ids a Sensus Update bootstrap embeds, mapped to their roles.
/// Positions are fixed in .rdata (confirmed live against the benelux EXE: ids 50 bytes
/// apart); the third id (index 2) is that region's vehicle map package, exactly as
/// sensus_update.py::extract_package_ids documents.
public record BootstrapIds(
    string AppRuntimePartnerId,
    string VehiclePartnerId,
    string VehiclePackageId,
    string UiPackageId,
    string AppRuntimePackageId);

public static class BootstrapIdentity
{
    public static BootstrapIds? From(byte[] data)
    {
        var scanned = BootstrapScanner.ExtractIds(data);
        if (scanned.Count < 5)
            return null;

        var first = scanned.Take(5).Select(s => s.Id).ToList();
        return new BootstrapIds(first[0], first[1], first[2], first[3], first[4]);
    }
}
