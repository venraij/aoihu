using System.IO;
using System.Reflection;

namespace SensusUpdate.Tests;

/// Resolves test fixtures from the project's Fixtures/ directory regardless of
/// the working directory the test host happens to run in: walk up from the test
/// assembly's own location until a directory containing Fixtures/ is found.
public static class FixturePath
{
    public static string Resolve(string name)
    {
        var dir = new FileInfo(typeof(FixturePath).Assembly.Location).Directory;
        for (; dir != null; dir = dir.Parent)
        {
            var candidate = Path.Combine(dir.FullName, "Fixtures", name);
            if (File.Exists(candidate))
                return candidate;
        }
        throw new DirectoryNotFoundException(
            $"Fixtures/{name} not found above {typeof(FixturePath).Assembly.Location}");
    }
}
