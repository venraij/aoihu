namespace SensusUpdate;

/// Formats byte counts in the binary units the stock tool shows (B..TB, one decimal).
public static class Humanizer
{
    private static readonly string[] Units = ["B", "KB", "MB", "GB", "TB"];

    public static string BinarySize(long bytes)
    {
        double value = bytes;
        foreach (var unit in Units)
        {
            if (value < 1024 || unit == Units[^1])
                return unit == "B" ? $"{(long)value} B" : Invariant($"{value:0.0} {unit}");
            value /= 1024;
        }
        return $"{bytes} B";
    }

    private static string Invariant(FormattableString s) => FormattableString.Invariant(s);
}
