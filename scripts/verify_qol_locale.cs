// Offline checker for the exact QOL-RU1-headerfix Terraria localization candidate.
// Invoke only in a fresh, read-only OS sandbox; no game entry point is called.
// Compile against .NET 8 BCL references. There are no compile-time game references.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.RegularExpressions;

internal static class LocaleCheck
{
    private const string TmlSha = "a77d5c150323acb3cf12dd13c5ce2b928eeced9b99768cd59f71a81a68027141";
    private const string Creative = "Mods.OreExcavator.Config.Server.CreativeMode.Description";
    private const string CreativeAlias = "Mods.OreExcavator.Configs.OreExcavatorConfig_Server.creativeMode.Tooltip";
    private const string WorldHeader = "Mods.OreExcavator.Config.Server.Headers.Items";
    private const string MissingSwapping = "Mods.OreExcavator.Swapping";
    private const string OldWorldHeader = "{$Mods.OreExcavator.Config.Server.Headers.Header}{$Mods.OreExcavator.Config.Common.HeaderBuffer} {$Mods.OreExcavator.Swapping}";
    private static readonly Version TmlVersion = new Version("2026.10.3.1");
    private static readonly Regex References = new Regex(@"{\$([\w\./]+)(?:@(\d+))?}");
    private static readonly Regex Arguments = new Regex(@"(?<={\^?)(\d+)(?=(?::[^\r\n]+?)?})");
    private static Type tmodType;
    private static Type loaderType;
    private static MethodInfo loadTranslations;
    private static object english;
    private static object russian;

    private sealed class Snapshot
    {
        internal List<(string Key, string Value)> English;
        internal List<(string Key, string Value)> Russian;
        internal string[] Entries;
        internal string[] HjsonOrder;
    }

    private static void Need(bool condition, string message)
    {
        if (!condition) throw new InvalidDataException(message);
    }

    private static string Digest(string path)
    {
        using var stream = File.OpenRead(path);
        return Convert.ToHexString(SHA256.HashData(stream)).ToLowerInvariant();
    }

    // Must run before TmodFile.Open: a legacy header would invoke its writing Upgrade().
    private static void Preflight(string path, string expectedHash, string name, string version)
    {
        Need(new FileInfo(path).Length <= 16 * 1024 * 1024, "Unexpected archive size");
        Need(Digest(path) == expectedHash, "Archive SHA mismatch: " + path);
        using var stream = File.OpenRead(path);
        using var reader = new BinaryReader(stream, Encoding.UTF8, leaveOpen: true);
        Need(Encoding.ASCII.GetString(reader.ReadBytes(4)) == "TMOD", "Not a TMOD archive");
        var formatVersion = new Version(reader.ReadString());
        Need(formatVersion >= new Version(0, 11) && formatVersion <= TmlVersion, "Unsupported TMOD header; refusing Open");
        byte[] expectedBodyHash = reader.ReadBytes(20);
        Need(reader.ReadBytes(256).Length == 256, "Truncated signature field");
        int bodyLength = reader.ReadInt32();
        long bodyStart = stream.Position;
        Need(bodyLength == stream.Length - bodyStart, "TMOD data length mismatch");
        Need(SHA1.HashData(stream).SequenceEqual(expectedBodyHash), "TMOD body hash mismatch");
        stream.Position = bodyStart;
        Need(reader.ReadString() == name && reader.ReadString() == version, "Unexpected mod identity/version");
        int count = reader.ReadInt32();
        Need(count > 0 && count <= 16384, "Invalid file table count");
        var names = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        long storedBytes = 0;
        for (int i = 0; i < count; i++) {
            string entry = reader.ReadString();
            int raw = reader.ReadInt32(), stored = reader.ReadInt32();
            Need(entry.Length > 0 && names.Add(entry), "Duplicate/empty archive member");
            Need(raw >= 0 && raw <= 64 * 1024 * 1024 && stored >= 0, "Invalid member size");
            storedBytes = checked(storedBytes + stored);
        }
        Need(names.Contains("Info"), "No Info member");
        Need(stream.Position + storedBytes == stream.Length, "File table does not cover archive payload");
    }

    // Use only installed runtime assets from the pinned game's dependency manifest.
    // No directory containing .tmod files participates in assembly resolution.
    private static void ConfigureDependencies(string game)
    {
        string tml = Path.Combine(game, "tModLoader.dll");
        var resolver = new AssemblyDependencyResolver(tml);
        using var deps = JsonDocument.Parse(File.ReadAllText(Path.Combine(game, "tModLoader.deps.json")).TrimStart('\ufeff'));
        var root = deps.RootElement;
        var target = root.GetProperty("targets").GetProperty(root.GetProperty("runtimeTarget").GetProperty("name").GetString());
        var paths = new Dictionary<string, List<string>>(StringComparer.OrdinalIgnoreCase);
        foreach (var library in target.EnumerateObject()) {
            if (!library.Value.TryGetProperty("runtime", out var assets)) continue;
            var libraryInfo = root.GetProperty("libraries").GetProperty(library.Name);
            string packagePath = libraryInfo.TryGetProperty("path", out var p) ? p.GetString() : library.Name;
            foreach (var asset in assets.EnumerateObject()) {
                if (!asset.Name.EndsWith(".dll", StringComparison.OrdinalIgnoreCase)) continue;
                string assemblyName = Path.GetFileNameWithoutExtension(asset.Name);
                if (!paths.TryGetValue(assemblyName, out var candidates)) paths[assemblyName] = candidates = new List<string>();
                foreach (string prefix in new[] { packagePath, library.Name, library.Name.ToLowerInvariant() }) {
                    string candidate = Path.GetFullPath(Path.Combine(game, "Libraries", prefix, asset.Name));
                    Need(candidate.StartsWith(game + Path.DirectorySeparatorChar, StringComparison.Ordinal), "Dependency escapes game directory");
                    if (File.Exists(candidate)) candidates.Add(candidate);
                }
            }
        }
        AssemblyLoadContext.Default.Resolving += (context, name) => {
            string resolved = resolver.ResolveAssemblyToPath(name);
            if (resolved != null) {
                resolved = Path.GetFullPath(resolved);
                Need(resolved.StartsWith(game + Path.DirectorySeparatorChar, StringComparison.Ordinal), "Resolved dependency outside game");
                return context.LoadFromAssemblyPath(resolved);
            }
            Need(name.Name != null && paths.ContainsKey(name.Name), "Unresolved installed dependency: " + name.FullName);
            var matches = paths[name.Name].Distinct(StringComparer.Ordinal).Where(path =>
                AssemblyName.ReferenceMatchesDefinition(AssemblyName.GetAssemblyName(path), name)).ToArray();
            Need(matches.Length == 1, "Ambiguous/missing installed dependency: " + name.FullName);
            return context.LoadFromAssemblyPath(matches[0]);
        };
        // Do not install a fallback native loader. Unresolved native requests fail explicitly.
        // This event is diagnostic, not a sandbox against normal CLR/native resolution.
        AssemblyLoadContext.Default.ResolvingUnmanagedDll += (assembly, name) =>
            throw new InvalidOperationException("Unexpected native dependency: " + name);
    }

    private static void AssertNoWatchersOrOverrides()
    {
        foreach (string fieldName in new[] { "changedFiles", "pendingFiles", "changedMods", "localizationFileWatchers" }) {
            FieldInfo field = loaderType.GetField(fieldName, BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic);
            Need(field != null, "Missing loader state field: " + fieldName);
            object value = field.GetValue(null);
            Need(value != null && (int)value.GetType().GetProperty("Count").GetValue(value) == 0,
                "Unexpected active loader state: " + fieldName);
        }
    }

    private static void BindLoader(string game)
    {
        Need(Digest(Path.Combine(game, "tModLoader.dll")) == TmlSha, "tModLoader assembly SHA mismatch");
        ConfigureDependencies(game);
        Assembly tml = AssemblyLoadContext.Default.LoadFromAssemblyPath(Path.Combine(game, "tModLoader.dll"));
        var buildInfo = tml.GetType("Terraria.ModLoader.BuildInfo", throwOnError: true);
        Need((Version)buildInfo.GetField("tMLVersion", BindingFlags.Public | BindingFlags.Static).GetValue(null) == TmlVersion,
            "Installed tModLoader version mismatch");
        tmodType = tml.GetType("Terraria.ModLoader.Core.TmodFile", throwOnError: true);
        loaderType = tml.GetType("Terraria.ModLoader.LocalizationLoader", throwOnError: true);
        var cultureType = tml.GetType("Terraria.Localization.GameCulture", throwOnError: true);
        var cultures = ((IEnumerable)cultureType.GetProperty("KnownCultures").GetValue(null)).Cast<object>().ToArray();
        var cultureName = cultureType.GetProperty("Name");
        english = cultures.Single(c => (string)cultureName.GetValue(c) == "en-US");
        russian = cultures.Single(c => (string)cultureName.GetValue(c) == "ru-RU");
        Need(ReferenceEquals(cultureType.GetProperty("DefaultCulture").GetValue(null), english), "Unexpected default culture");
        loadTranslations = loaderType.GetMethod("LoadTranslations", BindingFlags.NonPublic | BindingFlags.Static,
            binder: null, types: new[] { tmodType, cultureType }, modifiers: null);
        Need(loadTranslations != null, "Exact TmodFile overload not found");
        AssertNoWatchersOrOverrides();
    }

    private static List<(string Key, string Value)> ReadCulture(object file, object culture)
    {
        AssertNoWatchersOrOverrides();
        var rows = new List<(string, string)>();
        foreach (object value in (IEnumerable)loadTranslations.Invoke(null, new[] { file, culture })) {
            var tuple = (ITuple)value;
            Need(tuple.Length == 2 && tuple[0] is string && tuple[1] is string, "Unexpected loader result shape");
            rows.Add(((string)tuple[0], (string)tuple[1]));
        }
        AssertNoWatchersOrOverrides();
        return rows;
    }

    private static Snapshot Read(string path)
    {
        var constructor = tmodType.GetConstructor(BindingFlags.Instance | BindingFlags.NonPublic,
            binder: null, types: new[] { typeof(string), typeof(string), typeof(Version) }, modifiers: null);
        Need(constructor != null, "Expected internal TmodFile constructor missing");
        object file = constructor.Invoke(new object[] { path, null, null });
        using var lifetime = (IDisposable)tmodType.GetMethod("Open").Invoke(file, null);
        var entries = ((IEnumerable)file).Cast<object>().Select(e => (string)e.GetType().GetProperty("Name").GetValue(e)).ToArray();
        return new Snapshot {
            English = ReadCulture(file, english), Russian = ReadCulture(file, russian), Entries = entries,
            HjsonOrder = entries.Where(n => Path.GetExtension(n) == ".hjson").ToArray()
        };
    }

    private static Dictionary<string, string> Last(IEnumerable<(string Key, string Value)> rows)
    {
        var values = new Dictionary<string, string>(StringComparer.Ordinal);
        foreach (var row in rows) values[row.Key] = row.Value;
        return values;
    }

    private static Dictionary<string, string> Effective(Snapshot source)
    {
        // Autoload registers English keys; LoadModTranslations cannot add new keys.
        var values = Last(source.English);
        foreach (var row in source.Russian) if (values.ContainsKey(row.Key)) values[row.Key] = row.Value;
        return values;
    }

    private static string Expand(string key, Dictionary<string, string> values, HashSet<string> trace)
    {
        var active = new HashSet<string>(StringComparer.Ordinal);
        var cache = new Dictionary<string, string>(StringComparer.Ordinal);
        int operations = 0;
        string Find(string requested, string scope) {
            if (values.ContainsKey(requested)) return requested;
            string[] parts = scope.Split('.');
            for (int n = parts.Length; n > 0; n--) {
                string scoped = string.Join(".", parts.Take(n)) + "." + requested;
                if (values.ContainsKey(scoped)) return scoped;
            }
            throw new InvalidDataException("Unresolved copy reference: " + requested + " from " + scope);
        }
        string Visit(string current, int depth) {
            Need(depth <= 32 && ++operations <= 2048, "Copy reference limit exceeded");
            if (cache.TryGetValue(current, out string known)) return known;
            Need(values.ContainsKey(current), "Unregistered target/reference: " + current);
            Need(active.Add(current), "Cyclic copy reference: " + current);
            string expanded = References.Replace(values[current], match => {
                string referenced = Find(match.Groups[1].Value, current);
                trace.Add(referenced);
                string result = Visit(referenced, depth + 1);
                if (match.Groups[2].Success) {
                    int offset = int.Parse(match.Groups[2].Value, CultureInfo.InvariantCulture);
                    result = Arguments.Replace(result, m => checked(int.Parse(m.Groups[1].Value, CultureInfo.InvariantCulture) + offset).ToString(CultureInfo.InvariantCulture));
                }
                Need(result.Length <= 65536, "Expanded reference too long");
                return result;
            });
            Need(expanded.Length <= 65536 && !References.IsMatch(expanded), "Unresolved/oversized expanded value");
            active.Remove(current);
            cache[current] = expanded;
            return expanded;
        }
        return Visit(key, 0);
    }

    private static object Check(string name, string oldPath, string stagedPath, string oldHash, string stagedHash,
        Dictionary<string, string> expected, string[] aliases)
    {
        Snapshot old = Read(oldPath), staged = Read(stagedPath);
        Need(old.English.SequenceEqual(staged.English), name + ": ordered English translations changed");
        Need(staged.Entries.Length == old.Entries.Length + 1 && old.Entries.SequenceEqual(staged.Entries.Take(old.Entries.Length)),
            name + ": member order is not one appended row");
        Need(staged.Entries.Last().EndsWith("/ru-RU.hjson", StringComparison.Ordinal), name + ": last row is not a Russian locale");
        var en = Last(old.English);
        var before = Last(old.Russian);
        var after = Last(staged.Russian);
        var changed = before.Keys.Union(after.Keys, StringComparer.Ordinal).Where(k =>
            !before.TryGetValue(k, out string oldValue) || !after.TryGetValue(k, out string newValue) || oldValue != newValue)
            .OrderBy(k => k, StringComparer.Ordinal).ToArray();
        Need(changed.SequenceEqual(expected.Keys.OrderBy(k => k, StringComparer.Ordinal)), name + ": unexpected Russian key delta");
        foreach (var pair in expected) {
            Need(en.ContainsKey(pair.Key), "Target absent from English autoload registrations: " + pair.Key);
            Need(after.TryGetValue(pair.Key, out string actual) && actual == pair.Value, "Unexpected effective last value: " + pair.Key);
        }
        var oldEffective = Effective(old);
        var newEffective = Effective(staged);
        var rows = new List<object>();
        foreach (string key in expected.Keys.Concat(aliases)) {
            var trace = new HashSet<string>(StringComparer.Ordinal);
            string expanded = Expand(key, newEffective, trace);
            string oldExpanded = null;
            string oldExpansionStatus = "RESOLVED_STRICT";
            string expectedOldMissing = null;
            string oldExpansionError = null;
            if (key == WorldHeader) {
                Need(name == "OreExcavator" && oldEffective[key] == OldWorldHeader,
                    "Unexpected baseline world-header value");
                Need(!oldEffective.ContainsKey(MissingSwapping), "Missing baseline key unexpectedly exists");
                string expectedError = "Unresolved copy reference: " + MissingSwapping + " from " + WorldHeader;
                bool rejected = false;
                try {
                    Expand(key, oldEffective, new HashSet<string>(StringComparer.Ordinal));
                }
                catch (InvalidDataException error) {
                    Need(error.Message == expectedError, "Unexpected baseline header failure: " + error.Message);
                    oldExpansionError = error.Message;
                    rejected = true;
                }
                Need(rejected, "Baseline dangling Swapping reference did not fail strict expansion");
                oldExpansionStatus = "EXPECTED_UNRESOLVED_REFERENCE";
                expectedOldMissing = MissingSwapping;
                Need(expanded == "Настройки мира - Замена", "Unexpected expanded world header");
                Need(trace.SetEquals(new[] {
                    "Mods.OreExcavator.Config.Server.Headers.Header",
                    "Mods.OreExcavator.Config.Common.HeaderBuffer",
                    "Mods.OreExcavator.UI.Mode.Replacing"
                }), "Unexpected new world-header dependency chain");
            }
            else {
                oldExpanded = Expand(key, oldEffective, new HashSet<string>(StringComparer.Ordinal));
            }
            rows.Add(new {
                key, declared_in_english = en.ContainsKey(key), old_effective = oldEffective[key],
                old_expanded = oldExpanded, old_expansion_status = oldExpansionStatus,
                expected_old_unresolved_reference = expectedOldMissing, old_expansion_error = oldExpansionError,
                staged_effective = newEffective[key], staged_expanded = expanded,
                staged_expansion_status = "RESOLVED_STRICT",
                reference_keys = trace.OrderBy(k => k, StringComparer.Ordinal).ToArray()
            });
        }
        Need(Digest(oldPath) == oldHash && Digest(stagedPath) == stagedHash, name + ": file changed during checker execution");
        return new {
            name, original_sha256 = oldHash, staged_sha256 = stagedHash,
            en_us_unique_keys = en.Count, old_ru_unique_keys = before.Count, staged_ru_unique_keys = after.Count,
            english_order_and_values_unchanged = true, changed_keys = changed,
            staged_hjson_table_order = staged.HjsonOrder, target_results = rows
        };
    }

    private static int Main(string[] args)
    {
        try {
            Need(args.Length == 5, "Five arguments required: game directory, original Ore path, staged Ore path, original Fargo path, staged Fargo path");
            string game = Path.GetFullPath(args[0]).TrimEnd(Path.DirectorySeparatorChar);
            string oreOld = Path.GetFullPath(args[1]), oreNew = Path.GetFullPath(args[2]);
            string fargoOld = Path.GetFullPath(args[3]), fargoNew = Path.GetFullPath(args[4]);
            const string oreOldSha = "64d439086be53f53659ae7d4f11db55b3c9966a0b99075c71c8d95b114125489";
            const string oreNewSha = "779a1e037befc4972dc39c0bf4ca88ad6396b52a89fdd4490af9e59522724514";
            const string fargoOldSha = "08606f98ecd659923c9dd7dd1988e962a9cb5548f05665a1a15ccb8539656a12";
            const string fargoNewSha = "fab35888a9e14464e3af3aa20e5e48124c81443704bc7792273f21e9f27fe357";
            Preflight(oreOld, oreOldSha, "OreExcavator", "0.8.9");
            Preflight(oreNew, oreNewSha, "OreExcavator", "0.8.9");
            Preflight(fargoOld, fargoOldSha, "Fargowiltas", "3.3.6.7");
            Preflight(fargoNew, fargoNewSha, "Fargowiltas", "3.3.6.7");
            BindLoader(game);
            var ore = Check("OreExcavator", oreOld, oreNew, oreOldSha, oreNewSha, new Dictionary<string, string> {
                [Creative] = "При включении не будут выпадать предметы\nПредметы не будут расходоваться, и сила добычи будет игнорироваться. {$Mods.OreExcavator.Config.Common.Performance.EnableImproves}\nНо это также может быть рассмотрено как мошенничество... {$Mods.OreExcavator.Config.Common.WorkInProgress}",
                [WorldHeader] = "{$Mods.OreExcavator.Config.Server.Headers.Header}{$Mods.OreExcavator.Config.Common.HeaderBuffer} {$Mods.OreExcavator.UI.Mode.Replacing}",
                ["Mods.OreExcavator.Configs.OreExcavatorConfig_Client.modVersions.Label"] = "Версии модов"
            }, new[] { CreativeAlias });
            var fargo = Check("Fargowiltas", fargoOld, fargoNew, fargoOldSha, fargoNewSha, new Dictionary<string, string> {
                ["Mods.Fargowiltas.RecipeGroups.GoldenCrate"] = "Золотой ящик"
            }, Array.Empty<string>());
            AssertNoWatchersOrOverrides();
            Need(Digest(Path.Combine(game, "tModLoader.dll")) == TmlSha, "Runtime assembly changed");
            var assemblies = AppDomain.CurrentDomain.GetAssemblies().Where(a => !a.IsDynamic && !string.IsNullOrEmpty(a.Location)
                && Path.GetFullPath(a.Location).StartsWith(game + Path.DirectorySeparatorChar, StringComparison.Ordinal))
                .OrderBy(a => a.FullName, StringComparer.Ordinal)
                .Select(a => new { name = a.GetName().Name, path = a.Location, sha256 = Digest(a.Location) }).ToArray();
            Console.WriteLine(JsonSerializer.Serialize(new {
                state = "PASS_NATIVE_LOCALIZATION_LOADER_ONLY", tmodloader_version = TmlVersion.ToString(), tmodloader_sha256 = TmlSha,
                packages = new[] { ore, fargo }, loaded_game_assemblies = assemblies,
                game_entrypoint_called = false, mod_assemblies_requested = false, language_manager_reload_called = false,
                copy_expansion = "bounded dictionary model of official scope/remapping rules; not LanguageManager execution",
                player_ui_rendering = "NOT_RUN"
            }, new JsonSerializerOptions { WriteIndented = true }));
            return 0;
        }
        catch (Exception error) {
            while (error is TargetInvocationException && error.InnerException != null) error = error.InnerException;
            Console.WriteLine(JsonSerializer.Serialize(new { state = "FAIL", error_type = error.GetType().FullName, error = error.Message }));
            return 1;
        }
    }
}
