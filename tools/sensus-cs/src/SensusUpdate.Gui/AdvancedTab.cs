using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Threading.Tasks;
using Gtk;
using SensusUpdate;

namespace SensusUpdate.Gui;

// The Advanced tab: catalog auto-refresh wired to the tested Core engine.
//   Discover  -> list upstream regions missing from the catalog (reads regions.go only).
//   Add all   -> run the full bootstrap -> ids -> manifest -> AddRegion pipeline.
// Network runs off the UI thread; results are posted back through the captured
// SynchronizationContext (the tkinter queue+after port).
public static class AdvancedTab
{
    public static Widget Build(SynchronizationContext? ui)
    {
        var page = Gtk.Box.New(Orientation.Vertical, 6);

        var discover = Gtk.Button.NewWithLabel("Discover available regions");
        var addAll = Gtk.Button.NewWithLabel("Add all missing regions");
        var buttons = Gtk.Box.New(Orientation.Horizontal, 6);
        buttons.Append(discover);
        buttons.Append(addAll);
        page.Append(buttons);

        var log = Gtk.TextView.New();
        log.Editable = false;
        var scroll = Gtk.ScrolledWindow.New();
        scroll.SetChild(log);
        page.Append(scroll);

        discover.OnClicked += (_, _) => Run(ui, log, discoverOnly: true);
        addAll.OnClicked += (_, _) => Run(ui, log, discoverOnly: false);

        return page;
    }

    private static void Run(SynchronizationContext? ui, Gtk.TextView log, bool discoverOnly)
    {
        Task.Run(() =>
        {
            try
            {
                var slugs = FetchUpstreamSlugs();
                var catalog = Catalog.LoadDefault();
                var existing = catalog.Regions().Select(r => r.Slug).ToHashSet();
                var missing = slugs.Where(s => !existing.Contains(s)).ToList();

                if (discoverOnly)
                {
                    Post(ui, log, $"upstream: {slugs.Count} regions; {missing.Count} not in catalog");
                    foreach (var s in missing)
                        Post(ui, log, "  new: " + s);
                    return;
                }

                Func<string, byte[]?> fetchBootstrap = (url) => Http.GetBytesOrNull(url, 30);
                Func<string, PackageInfo> fetchManifest = (id) => Manifest.Parse(Http.FetchManifest(id));
                var refresher = new CatalogRefresher(fetchBootstrap, fetchManifest);
                var outcomes = refresher.Refresh(catalog, missing);
                foreach (var o in outcomes.Where(o => o.Status != "already-present"))
                    Post(ui, log, $"  {o.Slug}: {o.Status} {o.Detail}");
                Post(ui, log, CatalogRefresher.HasErrors(outcomes) ? "done with errors" : "done");
            }
            catch (Exception e)
            {
                Post(ui, log, "error: " + e.Message);
            }
        });
    }

    private static List<string> FetchUpstreamSlugs()
    {
        var go = Http.GetBytesOrNull(RegionDiscovery.RegionsGoUrl, 30);
        return go is null
            ? new List<string>()
            : RegionDiscovery.SlugsFromRegionsGo(Encoding.UTF8.GetString(go));
    }

    private static void Post(SynchronizationContext? ui, Gtk.TextView log, string line)
    {
        if (ui is null)
        {
            AppendLog(log, line);
            return;
        }
        ui.Post(_ => AppendLog(log, line), null);
    }

    private static void AppendLog(Gtk.TextView log, string line)
    {
        var buffer = log.Buffer;
        if (buffer is not null)
            buffer.Text += line + "\n";
    }
}
