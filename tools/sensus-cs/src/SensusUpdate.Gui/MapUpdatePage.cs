using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;
using Gtk;
using SensusUpdate;

namespace SensusUpdate.Gui;

/// The Map-update page: package picker + resolve, target picker (sticks / folder), and the
/// download / verify / eject actions. Every action runs off the UI thread and posts results
/// back through the captured SynchronizationContext. Selection is read at click time, so the
/// page does not depend on any change-event firing. Per-file status is shown in a grid; writing
/// to a USB stick asks for confirmation first. The three steps are styled as cards (`.card`);
/// primary actions carry `.suggested-action`, the destructive one `.destructive-action`. The
/// palette itself follows the system theme (see theme.css).
public sealed class MapUpdatePage
{
    private readonly Catalog catalog;
    private readonly Gtk.Window window;
    private readonly SynchronizationContext? ui;

    private readonly List<string> packageSpecs = new();
    private readonly List<string> packageEntries = new();
    private readonly List<Stick> sticks = new();

    private Gtk.DropDown packagePicker = null!;
    private Gtk.DropDown targetPicker = null!;
    private Gtk.Label packageInfo = null!;
    private Gtk.Label capacityLabel = null!;
    private Gtk.ProgressBar progress = null!;
    private Gtk.Label percentLabel = null!;
    private Gtk.Grid fileGrid = null!;
    private Gtk.TextView log = null!;
    private Gtk.ScrolledWindow logScroll = null!;

    private readonly List<Gtk.Widget> gridRows = new();
    private readonly List<Gtk.Label> statusLabels = new();

    private PackageInfo? resolved;
    private GeofenceVerdict? geo;
    private string? chosenFolder;
    private int lastPct = -1;

    private MapUpdatePage(Catalog catalog, Gtk.Window window, SynchronizationContext? ui)
    {
        this.catalog = catalog;
        this.window = window;
        this.ui = ui;
    }

    public static Gtk.Widget Build(Catalog catalog, Gtk.Window window, SynchronizationContext? ui)
        => new MapUpdatePage(catalog, window, ui).BuildUi();

    private Gtk.Widget BuildUi()
    {
        var root = Gtk.Box.New(Orientation.Vertical, 12);
        root.MarginTop = 12; root.MarginBottom = 12; root.MarginStart = 12; root.MarginEnd = 12;

        root.Append(BuildPackageCard());
        root.Append(BuildTargetCard());
        root.Append(BuildDownloadCard());
        return root;
    }

    /// A styled "card": subtle themed surface + bold title, per theme.css `.card`.
    private static Gtk.Widget MakeCard(string title, Gtk.Widget content)
    {
        var card = Gtk.Box.New(Orientation.Vertical, 8);
        card.AddCssClass("card");
        var titleLbl = Gtk.Label.New(title);
        titleLbl.AddCssClass("card-title");
        titleLbl.Xalign = 0;
        card.Append(titleLbl);
        card.Append(content);
        return card;
    }

    // ---- Card 1: package ----------------------------------------------------
    private Gtk.Widget BuildPackageCard()
    {
        foreach (var r in catalog.Regions())
        {
            packageSpecs.Add(r.Slug);
            packageEntries.Add($"{r.Slug} — {r.Product}");
        }
        foreach (var s in catalog.Shared())
        {
            packageSpecs.Add(s.Name);
            packageEntries.Add($"{s.Name} (shared)");
        }

        packagePicker = Gtk.DropDown.NewFromStrings(packageEntries.ToArray());
        packagePicker.SetValign(Align.Center);
        var resolve = Gtk.Button.NewWithLabel("Resolve");
        resolve.AddCssClass("suggested-action");
        resolve.SetValign(Align.Center);
        resolve.OnClicked += (_, _) => ResolveSelected();

        packageInfo = Gtk.Label.New("pick a package, then Resolve");
        packageInfo.Xalign = 0;

        var row = Gtk.Box.New(Orientation.Horizontal, 6);
        row.Append(packagePicker);
        row.Append(resolve);

        var box = Gtk.Box.New(Orientation.Vertical, 6);
        box.Append(row);
        box.Append(packageInfo);
        return MakeCard("1 · Package", box);
    }

    private void ResolveSelected()
    {
        long i = packagePicker.Selected;
        if (i < 0 || i >= packageSpecs.Count) return;
        var spec = packageSpecs[(int)i];
        Task.Run(() =>
        {
            try
            {
                var (pkg, label) = PackageResolver.Resolve(spec, catalog,
                    id => Manifest.Parse(Http.FetchManifest(id)));
                var g = Geofence.StatusAsync(pkg);
                Post(() =>
                {
                    resolved = pkg;
                    geo = g;
                    var gate = g.Allowed is null ? "unknown" : g.Allowed.Value ? "allowed" : "BLOCKED";
                    packageInfo.SetText($"{label}\nPRODUCT  {pkg.Name}\nVERSION  {pkg.VersionName}\n"
                        + $"PAYLOAD  {pkg.Files.Count} file(s)\nGEOFENCE  {gate}: {g.Detail}");
                    BuildFileGrid(pkg);
                    UpdateCapacity();
                });
            }
            catch (Exception e)
            {
                Post(() => packageInfo.SetText("resolve failed: " + e.Message));
            }
        });
    }

    // ---- Card 2: target -----------------------------------------------------
    private Gtk.Widget BuildTargetCard()
    {
        RescanSticks();
        targetPicker = Gtk.DropDown.NewFromStrings(TargetEntries().ToArray());
        targetPicker.SetValign(Align.Center);
        var browse = Gtk.Button.NewWithLabel("Browse…");
        browse.SetValign(Align.Center);
        browse.OnClicked += (_, _) => BrowseFolder();
        var rescan = Gtk.Button.NewWithLabel("Rescan");
        rescan.SetValign(Align.Center);
        rescan.OnClicked += (_, _) => { RescanSticks(); targetPicker.SetModel(Gtk.StringList.New(TargetEntries().ToArray())); UpdateCapacity(); };

        capacityLabel = Gtk.Label.New("no target selected");
        capacityLabel.Xalign = 0;
        capacityLabel.AddCssClass("muted");

        var row = Gtk.Box.New(Orientation.Horizontal, 6);
        row.Append(targetPicker);
        row.Append(browse);
        row.Append(rescan);

        var box = Gtk.Box.New(Orientation.Vertical, 6);
        box.Append(row);
        box.Append(capacityLabel);
        return MakeCard("2 · Target", box);
    }

    private string[] TargetEntries()
    {
        var entries = sticks.Select(s => $"{s.Mount}  ({s.Fstype}, {s.Label}, {Humanizer.BinarySize(s.Size)})").ToList();
        entries.Add("Choose folder…");
        return [.. entries];
    }

    private void RescanSticks()
    {
        sticks.Clear();
        try { sticks.AddRange(Sticks.List()); } catch { /* no sticks / lsblk missing */ }
    }

    private async void BrowseFolder()
    {
        try
        {
            var dialog = Gtk.FileDialog.New();
            dialog.Title = "Choose target folder";
            var file = await dialog.SelectFolderAsync(window);
            if (file is not null)
            {
                var path = file.GetPath();
                Post(() => { chosenFolder = path; UpdateCapacity(); });
            }
        }
        catch { /* user cancelled the dialog */ }
    }

    private (string? path, string? fstype, Stick? stick) ResolveTarget()
    {
        long i = targetPicker.Selected;
        if (i >= 0 && i < sticks.Count)
        {
            var s = sticks[(int)i];
            return (s.Mount, s.Fstype, s);
        }
        if (!string.IsNullOrEmpty(chosenFolder))
            return (chosenFolder, null, null);
        return (null, null, null);
    }

    private void UpdateCapacity()
    {
        var (path, fstype, _) = ResolveTarget();
        if (path is null) { capacityLabel.SetText("no target selected"); return; }
        var total = resolved?.Files.Sum(f => f.Size);
        var free = FreeBytes(path);
        var verdict = CapacityAdvisor.Evaluate(path, free, total, fstype, CapacityAdvisor.RecommendedGb("default"));
        capacityLabel.SetText(verdict.Message);
    }

    private static long FreeBytes(string path)
    {
        try { return new DriveInfo(Path.GetPathRoot(path) ?? path).AvailableFreeSpace; }
        catch { return 0; }
    }

    // ---- Card 3: download / verify / eject ----------------------------------
    private Gtk.Widget BuildDownloadCard()
    {
        var download = Gtk.Button.NewWithLabel("Download");
        download.AddCssClass("suggested-action");
        download.OnClicked += (_, _) => StartDownload();
        var verify = Gtk.Button.NewWithLabel("Verify");
        verify.OnClicked += (_, _) => StartVerify();
        var eject = Gtk.Button.NewWithLabel("Eject stick");
        eject.AddCssClass("destructive-action");
        eject.OnClicked += (_, _) => DoEject();

        var buttons = Gtk.Box.New(Orientation.Horizontal, 6);
        buttons.Append(download);
        buttons.Append(verify);
        buttons.Append(eject);

        progress = Gtk.ProgressBar.New();
        progress.Fraction = 0;
        progress.Hexpand = true;               // fill the row instead of sitting tiny
        percentLabel = Gtk.Label.New("0%");
        var progressRow = Gtk.Box.New(Orientation.Horizontal, 6);
        progressRow.Append(progress);
        progressRow.Append(percentLabel);

        fileGrid = Gtk.Grid.New();
        fileGrid.SetColumnSpacing(12);
        fileGrid.SetRowSpacing(4);
        fileGrid.Hide();                        // no dead space until a package is resolved

        log = Gtk.TextView.New();
        log.Editable = false;
        log.Monospace = true;
        log.WrapMode = Gtk.WrapMode.Word;       // wrap long log lines instead of clipping them
        log.AddCssClass("log");
        logScroll = Gtk.ScrolledWindow.New();
        logScroll.SetChild(log);
        logScroll.SetMinContentHeight(220);     // a usable log area, not a 2-line strip
        logScroll.Hide();                       // no dead space until the first log line

        var box = Gtk.Box.New(Orientation.Vertical, 6);
        box.Append(buttons);
        box.Append(progressRow);
        box.Append(fileGrid);
        box.Append(logScroll);
        return MakeCard("3 · Download", box);
    }

    private void StartDownload()
    {
        if (resolved is null) { Log("resolve a package first"); return; }
        if (geo is { Allowed: false }) { Log("geofence blocks this package for your region"); return; }
        var (path, fstype, stick) = ResolveTarget();
        if (path is null) { Log("choose a target"); return; }

        // cmd_usb: a stick the IHU cannot read is a hard block — reformat it, never write to it.
        if (stick is not null && !StickPolicy.IsIhuReadable(stick.Fstype))
        { Log(StickPolicy.UnreadableStickMessage(stick.Fstype)); return; }

        var total = resolved.Files.Sum(f => f.Size);
        var verdict = CapacityAdvisor.Evaluate(path, FreeBytes(path), total, fstype,
            CapacityAdvisor.RecommendedGb("default"));
        if (verdict.Level == CapacityLevel.Danger) { Log(verdict.Message); return; }

        // cmd_usb warns (but proceeds) when the stick already holds content.
        if (stick is not null)
        {
            var nonEmpty = StickPolicy.NonEmptyWarning(path);
            if (nonEmpty is not null) Log(nonEmpty);
        }

        var pkg = resolved;
        // Writing to a removable stick is destructive — confirm first; a folder does not need it.
        if (stick is not null)
            ConfirmStickWrite(stick, pkg, () => RunDownload(pkg, path, StickPolicy.InstructionStick));
        else
            RunDownload(pkg, path, StickPolicy.InstructionFolder);
    }

    private void RunDownload(PackageInfo pkg, string path, string instruction)
    {
        lastPct = -1;
        Task.Run(() =>
        {
            try
            {
                var nodes = Nodes.Pick(Nodes.Parse(Http.FetchNodelist(pkg.PartnerId)));
                DownloadCoordinator.Run(pkg, nodes, path, StateStore.StatePath(), OnProgress,
                    onFileDone: UpdateFileStatus);
                Post(() =>
                {
                    progress.Fraction = 1; percentLabel.SetText("100%");
                    Log("done — files verified");
                    Log(instruction);
                });
            }
            catch (Exception e)
            {
                Post(() => Log("download failed: " + e.Message));
            }
        });
    }

    private void ConfirmStickWrite(Stick stick, PackageInfo pkg, Action onConfirm)
    {
        var dlg = Gtk.Dialog.New();
        dlg.Title = "Write to USB stick?";
        dlg.Modal = true;
        dlg.TransientFor = window;
        dlg.DefaultWidth = 440;
        // No fixed height: a fixed height left dead space below the content; size to content instead.

        var content = (Gtk.Box)dlg.GetContentArea();
        var box = Gtk.Box.New(Orientation.Vertical, 10);
        box.MarginTop = 18; box.MarginBottom = 14;
        box.MarginStart = 22; box.MarginEnd = 22;
        var heading = Gtk.Label.New("Write to USB stick?");
        heading.AddCssClass("card-title");   // bold via theme.css
        heading.Xalign = 0;
        var body = Gtk.Label.New(
            $"Write {pkg.Name} to {stick.Mount} ({stick.Label})?\n\n" +
            "All data on the stick will be overwritten and cannot be recovered.");
        body.Xalign = 0;
        body.Wrap = true;
        box.Append(heading);
        box.Append(body);
        content.Append(box);

        dlg.AddButton("Cancel", 0);
        var write = dlg.AddButton("Write", 1);
        write.AddCssClass("suggested-action");   // emphasise the affirmative action
        dlg.SetDefaultResponse(0);
        dlg.OnResponse += (_, args) =>
        {
            var response = args.ResponseId;
            dlg.Destroy();
            if (response == 1) onConfirm();
        };
        dlg.Present();
    }

    private void OnProgress(string file, long done, long total)
    {
        var pct = total > 0 ? (int)(done * 100 / total) : 0;
        if (pct == lastPct) return;
        lastPct = pct;
        Post(() => { progress.Fraction = pct / 100.0; percentLabel.SetText($"{pct}%  {file}"); });
    }

    private void StartVerify()
    {
        if (resolved is null) { Log("resolve a package first"); return; }
        var (path, _, _) = ResolveTarget();
        if (path is null) { Log("choose a target"); return; }
        var pkg = resolved;
        Post(() => { foreach (var l in statusLabels) l.SetText("…"); });
        Task.Run(() =>
        {
            foreach (var f in pkg.Files)
            {
                var p = Path.Combine(path, f.Path.Replace('/', Path.DirectorySeparatorChar));
                var v = Verifier.VerifyFile(f, p);
                UpdateFileStatus(f.Path, v.Ok);
            }
        });
    }

    private void DoEject()
    {
        var (_, _, stick) = ResolveTarget();
        if (stick is null) { Log("no stick selected to eject"); return; }
        Task.Run(() =>
        {
            var (ok, message) = Ejector.Eject(stick);
            Post(() => Log(message));
        });
    }

    // ---- per-file status grid ----------------------------------------------
    private void BuildFileGrid(PackageInfo pkg)
    {
        ClearGrid();
        fileGrid.Attach(Header("FILE"), 0, 0, 1, 1);
        fileGrid.Attach(Header("SIZE"), 1, 0, 1, 1);
        fileGrid.Attach(Header("STATUS"), 2, 0, 1, 1);
        for (int i = 0; i < pkg.Files.Count; i++)
        {
            var f = pkg.Files[i];
            var name = LeftAligned(f.Path);
            var size = LeftAligned(Humanizer.BinarySize(f.Size));
            var status = LeftAligned("—");
            fileGrid.Attach(name, 0, i + 1, 1, 1);
            fileGrid.Attach(size, 1, i + 1, 1, 1);
            fileGrid.Attach(status, 2, i + 1, 1, 1);
            gridRows.Add(name); gridRows.Add(size); gridRows.Add(status);
            statusLabels.Add(status);
        }
        fileGrid.Show();
    }

    private void ClearGrid()
    {
        foreach (var w in gridRows) fileGrid.Remove(w);
        gridRows.Clear();
        statusLabels.Clear();
    }

    private static Gtk.Label Header(string text) => LeftAligned(text);

    private static Gtk.Label LeftAligned(string text)
    {
        var label = Gtk.Label.New(text);
        label.Xalign = 0;
        return label;
    }

    private void UpdateFileStatus(string path, bool ok)
    {
        int idx = resolved?.Files.FindIndex(f => f.Path == path) ?? -1;
        Post(() =>
        {
            if (idx >= 0 && idx < statusLabels.Count)
            {
                var label = statusLabels[idx];
                label.SetText(ok ? "ok" : "FAIL");
                label.RemoveCssClass("ok");
                label.RemoveCssClass("danger");
                label.AddCssClass(ok ? "ok" : "danger");
            }
            Log($"{path}: {(ok ? "ok" : "FAILED")}");
        });
    }

    // ---- helpers ------------------------------------------------------------
    private void Log(string line)
    {
        logScroll.Show();                      // reveal the log on first output
        AppendLog(log, line);
    }

    private static void AppendLog(Gtk.TextView log, string line)
    {
        var buffer = log.Buffer;
        if (buffer is not null)
            buffer.Text += line + "\n";
    }

    private void Post(Action action)
    {
        if (ui is null) { action(); return; }
        ui.Post(_ => action(), null);
    }
}
