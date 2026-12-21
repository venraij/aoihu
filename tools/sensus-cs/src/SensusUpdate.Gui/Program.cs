using System;
using GLib;
using Gtk;
using SensusUpdate;

namespace SensusUpdate.Gui;

public static class Program
{
    public static int Main(string[] args)
    {
        if (Environment.GetEnvironmentVariable("SENSUS_REFRESH") == "1")
            return CatalogRefresh.RunConsole();

        var app = Gtk.Application.New("org.aoihu.sensusupdate", Gio.ApplicationFlags.FlagsNone);
        app.OnActivate += (sender, _) =>
        {
            var window = Gtk.ApplicationWindow.New((Gtk.Application) sender);
            window.Title = "Sensus Update";
            window.SetDefaultSize(900, 680);
            ApplyTheme();

            var ui = System.Threading.SynchronizationContext.Current;
            var root = Gtk.Box.New(Orientation.Vertical, 0);
            var notebook = Gtk.Notebook.New();
            Gtk.Widget mapPage;
            try { mapPage = MapUpdatePage.Build(Catalog.LoadDefault(), window, ui); }
            catch (Exception e) { mapPage = Gtk.Label.New("catalog error: " + e.Message); }
            notebook.AppendPage(mapPage, Gtk.Label.New("Map update"));
            notebook.AppendPage(AdvancedTab.Build(ui), Gtk.Label.New("Advanced"));
            root.Append(notebook);
            window.SetChild(root);

            if (Environment.GetEnvironmentVariable("SENSUS_GUI_SELFTEST") == "1")
                GLib.Functions.TimeoutAdd(1000, 0, () => { window.Close(); return false; });
            window.Show();
        };
        return app.RunWithSynchronizationContext(null);
    }

    /// Applies theme.css (ported from the Python PALETTE) at application priority so it wins
    /// over the default theme. Cosmetic only — a missing/broken file must never block startup.
    private static void ApplyTheme()
    {
        try
        {
            var cssPath = Path.Combine(AppContext.BaseDirectory, "theme.css");
            if (!File.Exists(cssPath)) return;
            var provider = Gtk.CssProvider.New();
            provider.LoadFromPath(cssPath);
            var display = Gdk.Display.GetDefault();
            if (display is not null)
                Gtk.StyleContext.AddProviderForDisplay(display, provider, 600);
        }
        catch { /* theming is cosmetic; never block startup */ }
    }
}
