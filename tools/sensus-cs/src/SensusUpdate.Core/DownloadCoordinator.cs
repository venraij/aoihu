using System;
using System.Collections.Generic;
using System.IO;
using System.Threading;

namespace SensusUpdate;

/// Multi-file download orchestration: download, verify, and record each manifest file,
/// updating the shared transfers.json state after EVERY file (the crash-resume guarantee
/// sensus_gui.py relies on) and surfacing progress. The node list and state path are
/// parameters so the whole flow is offline-testable against a local server.
public static class DownloadCoordinator
{
    public static void Run(
        PackageInfo pkg, List<Node> nodes, string destDir, string statePath,
        Downloader.ProgressFn? progress = null, CancellationToken ct = default,
        Action<string, bool>? onFileDone = null)
    {
        var state = StateStore.Load(statePath);
        var key = $"{pkg.PackageId}|{Path.GetFullPath(destDir)}";
        var record = state.TryGetValue(key, out var existing)
            ? existing
            : new TransferRecord(pkg.PackageId, pkg.Name, destDir, "", new());

        foreach (var file in pkg.Files)
        {
            ct.ThrowIfCancellationRequested();
            Downloader.DownloadFile(pkg, nodes, file, destDir, progress);

            var dest = Path.Combine(destDir, file.Path.Replace('/', Path.DirectorySeparatorChar));
            var verdict = Verifier.VerifyFile(file, dest);
            record.Files[file.Path] = new FileState(file.Size, verdict.Ok ? "ok" : "failed");
            record = record with { Updated = DateTimeOffset.UtcNow.ToString("O") };
            state[key] = record;
            StateStore.Save(state, statePath);   // after every file: resume survives a crash

            onFileDone?.Invoke(file.Path, verdict.Ok);

            if (!verdict.Ok)
                throw new DownloadFailed($"{file.Path}: {verdict.Reason}");
        }
    }
}
