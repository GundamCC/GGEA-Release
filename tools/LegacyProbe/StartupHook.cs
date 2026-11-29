using System.Reflection;
using System.Text.Json;

// 在正式旧 EXE 自带的运行时调用其设置页使用的入口；全程使用原版发现、网络、校验和安装逻辑。
public static class StartupHook
{
    public static void Initialize()
    {
        // 新版 EXE 的发布自检须以正常运行时启动。
        Environment.SetEnvironmentVariable("DOTNET_STARTUP_HOOKS", null);
        var resultPath = Environment.GetEnvironmentVariable("GGEA_PROBE_RESULT")!;
        try
        {
            var result = VerifyAsync().GetAwaiter().GetResult();
            File.WriteAllText(resultPath, JsonSerializer.Serialize(result));
            Environment.Exit(0);
        }
        catch (Exception error)
        {
            File.WriteAllText(resultPath, error.ToString());
            Environment.Exit(1);
        }
    }

    private static async Task<object> VerifyAsync()
    {
        string target = Environment.GetEnvironmentVariable("GGEA_PROBE_VERSION")!;
        string root = AppContext.BaseDirectory;
        var app = Assembly.Load("GGEA");
        var current = app.GetName().Version!;
        if (current != new Version(1, 5, 20, 1))
            throw new InvalidDataException($"旧客户端版本不符：{current}");
        var clientType = app.GetType("GGEA.App.Updates.OnlineUpdateClient", true)!;
        using var client = (IDisposable)Activator.CreateInstance(clientType, root, null, null)!;
        using var deadline = new CancellationTokenSource(TimeSpan.FromMinutes(29));
        var ct = deadline.Token;
        var check = (Task)clientType.GetMethod("CheckAsync")!.Invoke(client, [current, ct])!;
        await check;
        var release = check.GetType().GetProperty("Result")!.GetValue(check)
            ?? throw new InvalidDataException("旧客户端未发现更新");
        if (release.GetType().GetProperty("Version")!.GetValue(release)?.ToString() != target)
            throw new InvalidDataException("旧客户端发现的目标版本不符");

        var traffic = Activator.CreateInstance(app.GetType("GGEA.App.Updates.UpdateDownloadTraffic", true)!)!;
        var bytes = traffic.GetType().GetProperty("Bytes")!;
        var download = (Task<string>)clientType.GetMethod("DownloadAsync")!.Invoke(client,
            [release, new Progress<double>(), ct, traffic])!;
        string package;
        try { package = await download; }
        catch (Exception e) { throw new IOException($"原版下载失败，已读取 {bytes.GetValue(traffic)} 字节", e); }
        var manifestPath = Path.Combine(package, "build-info.json");
        using var json = JsonDocument.Parse(File.ReadAllText(manifestPath));
        if (json.RootElement.GetProperty("version").GetString() != target)
            throw new InvalidDataException("重建清单版本不符");
        var launcher = app.GetType("GGEA.App.Updates.UpdateLauncher", true)!;
        const BindingFlags members = BindingFlags.Static | BindingFlags.NonPublic | BindingFlags.Public;
        launcher.GetMethod("SelectContent", members)!.Invoke(null, [root]);
        var applied = (Task<bool>)launcher.GetMethod("ApplyAsync", members)!.Invoke(null, [package, target, ct])!;
        await applied;
        var store = app.GetType("GGEA.App.Updates.VersionStore", true)!;
        var selected = (string)store.GetMethod("SelectedDirectory", members)!.Invoke(null, [root, true])!;
        using var installed = JsonDocument.Parse(File.ReadAllText(Path.Combine(selected, "build-info.json")));
        if (installed.RootElement.GetProperty("version").GetString() != target)
            throw new InvalidDataException("旧客户端重启选择的版本不符");
        return new { baseline = current.ToString(), version = target, downloadedBytes = (long)bytes.GetValue(traffic)!,
            files = installed.RootElement.GetProperty("files").EnumerateObject().Count() };
    }
}
