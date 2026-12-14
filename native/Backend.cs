using System.Diagnostics;
using System.Net;
using System.Net.Http;
using System.Net.Http.Json;
using System.Net.Sockets;
using System.Security.Cryptography;
using System.Text.Json.Nodes;

namespace VigilAI.Native;
public sealed class Backend : IAsyncDisposable
{
    public HttpClient Client { get; private set; } = null!;
    private Process? process;
    public string DataDirectory { get; private set; } = "";
    public async Task Start()
    {
        var config = Path.Combine(AppContext.BaseDirectory, "desktop-config.json");
        var settings = File.Exists(config) ? JsonNode.Parse(await File.ReadAllTextAsync(config)) : null;
        DataDirectory = Environment.GetEnvironmentVariable("VIGIL_DATA") ?? settings?["data_directory"]?.ToString()
            ?? Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "VigilAI", "data");
        using var probe = new TcpListener(IPAddress.Loopback, 0);
        probe.Start(); var port = ((IPEndPoint)probe.LocalEndpoint).Port; probe.Stop();
        var token = Convert.ToHexString(RandomNumberGenerator.GetBytes(32));
        Client = new HttpClient(new HttpClientHandler { CookieContainer = new CookieContainer(), UseProxy = false })
            { BaseAddress = new Uri($"http://127.0.0.1:{port}/"), Timeout = TimeSpan.FromMinutes(30) };
        Client.DefaultRequestHeaders.Add("X-Vigil-Local", "1");
        Client.DefaultRequestHeaders.Add("X-Vigil-Desktop", token);
        var exe = Path.Combine(AppContext.BaseDirectory, "backend", "VigilAI.exe");
        if (!File.Exists(exe)) throw new FileNotFoundException("The local backend is missing. Reinstall the complete VigilAI package.");
        var info = new ProcessStartInfo(exe) { UseShellExecute = false, CreateNoWindow = true, WorkingDirectory = Path.GetDirectoryName(exe)! };
        foreach (var arg in new[] { "--native", "--no-browser", "--port", port.ToString(), "--data-dir", DataDirectory }) info.ArgumentList.Add(arg);
        info.Environment["VIGIL_DESKTOP_TOKEN"] = token;
        process = Process.Start(info) ?? throw new Exception("Could not start the local backend.");
        for (int i = 0; i < 120; i++)
        {
            if (process.HasExited) throw new Exception("The local backend stopped during startup. Close other VigilAI windows and try again.");
            try { await Get("auth/status"); return; } catch (HttpRequestException) { await Task.Delay(500); }
        }
        throw new TimeoutException("The local backend did not become ready.");
    }
    public Task<JsonNode> Get(string path) => Send(HttpMethod.Get, path);
    public Task<JsonNode> Post(string path, object data) => Send(HttpMethod.Post, path, JsonContent.Create(data));
    public async Task<JsonNode> Send(HttpMethod method, string path, HttpContent? content = null)
    {
        using var response = await Client.SendAsync(new HttpRequestMessage(method, "api/" + path) { Content = content });
        var text = await response.Content.ReadAsStringAsync();
        if (!response.IsSuccessStatusCode)
        {
            string error;
            try { error = JsonNode.Parse(text)?["detail"]?.ToString() ?? text; } catch { error = text; }
            throw new Exception(response.StatusCode == HttpStatusCode.Unauthorized ? "Workspace locked. Use Unlock to sign in again." : error);
        }
        return JsonNode.Parse(text) ?? new JsonObject();
    }
    public async Task Save(string path, string destination)
    {
        using var response = await Client.GetAsync("api/" + path, HttpCompletionOption.ResponseHeadersRead);
        if (!response.IsSuccessStatusCode) throw new Exception(await response.Content.ReadAsStringAsync());
        await using var stream = File.Create(destination);
        await response.Content.CopyToAsync(stream);
    }
    public async ValueTask DisposeAsync()
    {
        if (process is { HasExited: false })
        {
            try { await Post("desktop/stop", new { }).WaitAsync(TimeSpan.FromSeconds(3)); await process.WaitForExitAsync().WaitAsync(TimeSpan.FromSeconds(8)); }
            catch { if (!process.HasExited) process.Kill(true); }
        }
        process?.Dispose(); Client?.Dispose();
    }
    public void Stop()
    {
        // Window.Closed cannot await shutdown: WinUI may exit before an async
        // handler resumes. Complete cleanup on a worker before returning.
        try { Task.Run(async () => await DisposeAsync()).GetAwaiter().GetResult(); }
        catch { if (process is { HasExited: false }) process.Kill(true); }
    }
}
