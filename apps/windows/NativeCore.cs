using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Security;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Web.Script.Serialization;

namespace CodePulse
{
    public static class Json
    {
        public static JavaScriptSerializer Serializer()
        {
            return new JavaScriptSerializer { MaxJsonLength = int.MaxValue, RecursionLimit = 60 };
        }

        public static string Serialize(object value)
        {
            return Serializer().Serialize(value);
        }

        public static object Parse(string text)
        {
            if (string.IsNullOrWhiteSpace(text)) return null;
            return Serializer().DeserializeObject(text);
        }

        public static Dictionary<string, object> AsDict(object value)
        {
            return value as Dictionary<string, object>;
        }

        public static object[] AsList(object value)
        {
            return value as object[];
        }

        public static Dictionary<string, object> ToDict(string json)
        {
            try { return AsDict(Parse(json)); } catch { return null; }
        }

        public static string Str(Dictionary<string, object> dict, string key)
        {
            if (dict == null || !dict.ContainsKey(key) || dict[key] == null) return "";
            return Convert.ToString(dict[key], CultureInfo.InvariantCulture);
        }

        public static int Int(Dictionary<string, object> dict, string key, int fallback)
        {
            if (dict == null || !dict.ContainsKey(key) || dict[key] == null) return fallback;
            try { return Convert.ToInt32(dict[key], CultureInfo.InvariantCulture); } catch { return fallback; }
        }

        public static long Long(Dictionary<string, object> dict, string key, long fallback)
        {
            if (dict == null || !dict.ContainsKey(key) || dict[key] == null) return fallback;
            try { return Convert.ToInt64(dict[key], CultureInfo.InvariantCulture); } catch { return fallback; }
        }

        public static bool Bool(Dictionary<string, object> dict, string key, bool fallback)
        {
            if (dict == null || !dict.ContainsKey(key) || dict[key] == null) return fallback;
            try { return Convert.ToBoolean(dict[key], CultureInfo.InvariantCulture); } catch { return fallback; }
        }

        public static bool Has(Dictionary<string, object> dict, string key)
        {
            return dict != null && dict.ContainsKey(key) && dict[key] != null;
        }

        public static string JsLiteral(string value)
        {
            return Serialize(value ?? "");
        }
    }

    public static class AppPaths
    {
        public static string Roaming = "";
        public static string Local = "";

        public static void Init()
        {
            string overrideRoot = Environment.GetEnvironmentVariable("CODEPULSE_DATA_DIR");
            if (!string.IsNullOrWhiteSpace(overrideRoot))
            {
                Roaming = Path.Combine(overrideRoot, "roaming");
                Local = Path.Combine(overrideRoot, "local");
            }
            else
            {
                Roaming = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "CODEPULSE");
                Local = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "CODEPULSE");
            }
            Directory.CreateDirectory(Roaming);
            Directory.CreateDirectory(Local);
        }

        public static string SettingsFile { get { return Path.Combine(Roaming, "settings.json"); } }
        public static string CacheFile { get { return Path.Combine(Local, "cache.json"); } }
        public static string QueueFile { get { return Path.Combine(Local, "queue.json"); } }
        public static string UpdatesDir { get { return Path.Combine(Local, "updates"); } }
    }

    public static class VersionUtil
    {
        public static bool IsValid(string value)
        {
            if (string.IsNullOrEmpty(value) || value.Length > 24) return false;
            string[] parts = value.Split('.');
            if (parts.Length < 2 || parts.Length > 4) return false;
            foreach (string part in parts)
            {
                if (part.Length == 0) return false;
                foreach (char c in part) if (c < '0' || c > '9') return false;
            }
            return true;
        }

        public static int Compare(string a, string b)
        {
            string[] pa = (a ?? "0").Split('.');
            string[] pb = (b ?? "0").Split('.');
            int n = Math.Max(pa.Length, pb.Length);
            for (int i = 0; i < n; i++)
            {
                int va = 0;
                int vb = 0;
                if (i < pa.Length) int.TryParse(pa[i].Trim(), out va);
                if (i < pb.Length) int.TryParse(pb[i].Trim(), out vb);
                if (va != vb) return va < vb ? -1 : 1;
            }
            return 0;
        }
    }

    public static class SiteUtil
    {
        public static string RootUrl(string startUrl)
        {
            Uri uri;
            if (!Uri.TryCreate(startUrl, UriKind.Absolute, out uri)) return "https://codepulse-app-ten.vercel.app";
            string port = uri.IsDefaultPort ? "" : ":" + uri.Port.ToString(CultureInfo.InvariantCulture);
            return uri.Scheme + "://" + uri.Host + port;
        }

        public static bool IsAllowedUpdateUrl(string url, string siteBase)
        {
            Uri target;
            Uri site;
            if (!Uri.TryCreate(url, UriKind.Absolute, out target)) return false;
            if (!Uri.TryCreate(siteBase, UriKind.Absolute, out site)) return false;
            if (target.Scheme == Uri.UriSchemeHttps) return true;
            if (target.Scheme == Uri.UriSchemeHttp)
            {
                bool sameOrigin = site.Scheme == Uri.UriSchemeHttp
                    && string.Equals(target.Host, site.Host, StringComparison.OrdinalIgnoreCase)
                    && target.Port == site.Port;
                return sameOrigin && IsLoopback(target.Host);
            }
            return false;
        }

        private static bool IsLoopback(string host)
        {
            return host == "127.0.0.1" || host == "localhost" || host == "::1";
        }
    }

    public class AppSettings
    {
        public readonly object Sync = new object();
        public bool Notifications = true;
        public bool ContestReminders = true;
        public bool DailyReminders = true;
        public string DailyReminderTime = "19:00";
        public bool QuietHours = false;
        public string QuietStart = "22:00";
        public string QuietEnd = "07:00";
        public bool AutoUpdateChecks = true;
        public bool OfflineSync = true;
        public bool BackgroundNotifications = true;
        public bool AppLock = false;
        public bool StartupOnLogin = false;
        public bool StartupMinimized = false;
        public bool MinimizeToTray = false;
        public string LastPollAt = "";
        public List<int> SeenNotificationIds = new List<int>();
        public List<string> SeenContestKeys = new List<string>();
        public string LastDailyReminderDate = "";
        public string LastLanguage = "en";
        public int WindowX = 0;
        public int WindowY = 0;
        public int WindowWidth = 1280;
        public int WindowHeight = 820;
        public bool WindowMaximized = false;
        public bool WindowPositionSaved = false;
        public bool TrayHintShown = false;
        public bool FirstRunShown = false;

        public static AppSettings Load()
        {
            AppSettings settings = new AppSettings();
            try
            {
                if (!File.Exists(AppPaths.SettingsFile)) return settings;
                Dictionary<string, object> dict = Json.ToDict(File.ReadAllText(AppPaths.SettingsFile, Encoding.UTF8));
                if (dict == null) return settings;
                settings.Notifications = Json.Bool(dict, "notifications", true);
                settings.ContestReminders = Json.Bool(dict, "contestReminders", true);
                settings.DailyReminders = Json.Bool(dict, "dailyReminders", true);
                string time = Json.Str(dict, "dailyReminderTime");
                if (IsValidTime(time)) settings.DailyReminderTime = time;
                settings.QuietHours = Json.Bool(dict, "quietHours", false);
                string quietStart = Json.Str(dict, "quietStart");
                if (IsValidTime(quietStart)) settings.QuietStart = quietStart;
                string quietEnd = Json.Str(dict, "quietEnd");
                if (IsValidTime(quietEnd)) settings.QuietEnd = quietEnd;
                settings.AutoUpdateChecks = Json.Bool(dict, "autoUpdateChecks", true);
                settings.OfflineSync = Json.Bool(dict, "offlineSync", true);
                settings.BackgroundNotifications = Json.Bool(dict, "backgroundNotifications", true);
                settings.AppLock = Json.Bool(dict, "appLock", false);
                settings.StartupOnLogin = Json.Bool(dict, "startupOnLogin", false);
                settings.StartupMinimized = Json.Bool(dict, "startupMinimized", false);
                settings.MinimizeToTray = Json.Bool(dict, "minimizeToTray", false);
                settings.LastPollAt = Json.Str(dict, "lastPollAt");
                settings.LastDailyReminderDate = Json.Str(dict, "lastDailyReminderDate");
                settings.LastLanguage = Json.Str(dict, "lastLanguage") == "fa" ? "fa" : "en";
                settings.WindowX = Json.Int(dict, "windowX", 0);
                settings.WindowY = Json.Int(dict, "windowY", 0);
                settings.WindowWidth = Math.Max(360, Json.Int(dict, "windowWidth", 1280));
                settings.WindowHeight = Math.Max(480, Json.Int(dict, "windowHeight", 820));
                settings.WindowMaximized = Json.Bool(dict, "windowMaximized", false);
                settings.WindowPositionSaved = Json.Bool(dict, "windowPositionSaved", settings.WindowX != 0 || settings.WindowY != 0);
                settings.TrayHintShown = Json.Bool(dict, "trayHintShown", false);
                settings.FirstRunShown = Json.Bool(dict, "firstRunShown", false);
                if (dict.ContainsKey("seenNotificationIds") && dict["seenNotificationIds"] != null)
                {
                    object[] raw = Json.AsList(dict["seenNotificationIds"]);
                    if (raw != null)
                    {
                        foreach (object item in raw)
                        {
                            try { settings.SeenNotificationIds.Add(Convert.ToInt32(item, CultureInfo.InvariantCulture)); } catch { }
                        }
                    }
                }
                if (dict.ContainsKey("seenContestKeys") && dict["seenContestKeys"] != null)
                {
                    object[] raw = Json.AsList(dict["seenContestKeys"]);
                    if (raw != null)
                    {
                        foreach (object item in raw)
                        {
                            if (item != null) settings.SeenContestKeys.Add(Convert.ToString(item, CultureInfo.InvariantCulture));
                        }
                    }
                }
            }
            catch
            {
                return new AppSettings();
            }
            return settings;
        }

        public static bool IsValidTime(string value)
        {
            if (string.IsNullOrEmpty(value) || value.Length != 5 || value[2] != ':') return false;
            int hour;
            int minute;
            return int.TryParse(value.Substring(0, 2), out hour) && int.TryParse(value.Substring(3, 2), out minute)
                && hour >= 0 && hour <= 23 && minute >= 0 && minute <= 59;
        }

        /** True while the user's local quiet hours are active. */
        public bool InLocalQuietHours()
        {
            if (!QuietHours) return false;
            int start = ParseMinutes(QuietStart, 22 * 60);
            int end = ParseMinutes(QuietEnd, 7 * 60);
            if (start == end) return false;
            int now = DateTime.Now.Hour * 60 + DateTime.Now.Minute;
            if (start < end) return now >= start && now < end;
            return now >= start || now < end;
        }

        private static int ParseMinutes(string value, int fallback)
        {
            if (!IsValidTime(value)) return fallback;
            return int.Parse(value.Substring(0, 2), CultureInfo.InvariantCulture) * 60
                + int.Parse(value.Substring(3, 2), CultureInfo.InvariantCulture);
        }

        public void Save()
        {
            lock (Sync)
            {
                try
                {
                    Dictionary<string, object> dict = new Dictionary<string, object>
                    {
                        { "notifications", Notifications },
                        { "contestReminders", ContestReminders },
                        { "dailyReminders", DailyReminders },
                        { "dailyReminderTime", DailyReminderTime },
                        { "quietHours", QuietHours },
                        { "quietStart", QuietStart },
                        { "quietEnd", QuietEnd },
                        { "autoUpdateChecks", AutoUpdateChecks },
                        { "offlineSync", OfflineSync },
                        { "backgroundNotifications", BackgroundNotifications },
                        { "appLock", AppLock },
                        { "startupOnLogin", StartupOnLogin },
                        { "startupMinimized", StartupMinimized },
                        { "minimizeToTray", MinimizeToTray },
                        { "lastPollAt", LastPollAt },
                        { "seenNotificationIds", SeenNotificationIds },
                        { "seenContestKeys", SeenContestKeys },
                        { "lastDailyReminderDate", LastDailyReminderDate },
                        { "lastLanguage", LastLanguage },
                        { "windowX", WindowX },
                        { "windowY", WindowY },
                        { "windowWidth", WindowWidth },
                        { "windowHeight", WindowHeight },
                        { "windowMaximized", WindowMaximized },
                        { "windowPositionSaved", WindowPositionSaved },
                        { "trayHintShown", TrayHintShown },
                        { "firstRunShown", FirstRunShown }
                    };
                    Directory.CreateDirectory(AppPaths.Roaming);
                    File.WriteAllText(AppPaths.SettingsFile, Json.Serialize(dict), new UTF8Encoding(false));
                }
                catch
                {
                }
            }
        }

        public bool UpdateFromBridge(string key, object value)
        {
            lock (Sync)
            {
                switch (key)
                {
                    case "notifications": Notifications = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "contestReminders": ContestReminders = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "dailyReminders": DailyReminders = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "dailyReminderTime":
                        if (!IsValidTime(Convert.ToString(value, CultureInfo.InvariantCulture))) return false;
                        DailyReminderTime = Convert.ToString(value, CultureInfo.InvariantCulture);
                        break;
                    case "quietHours": QuietHours = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "quietStart":
                        if (!IsValidTime(Convert.ToString(value, CultureInfo.InvariantCulture))) return false;
                        QuietStart = Convert.ToString(value, CultureInfo.InvariantCulture);
                        break;
                    case "quietEnd":
                        if (!IsValidTime(Convert.ToString(value, CultureInfo.InvariantCulture))) return false;
                        QuietEnd = Convert.ToString(value, CultureInfo.InvariantCulture);
                        break;
                    case "autoUpdateChecks": AutoUpdateChecks = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "offlineSync": OfflineSync = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "backgroundNotifications": BackgroundNotifications = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "appLock": AppLock = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "startupOnLogin":
                        StartupOnLogin = Convert.ToBoolean(value, CultureInfo.InvariantCulture);
                        FirstRunShown = true;
                        break;
                    case "startupMinimized": StartupMinimized = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    case "minimizeToTray": MinimizeToTray = Convert.ToBoolean(value, CultureInfo.InvariantCulture); break;
                    default: return false;
                }
            }
            Save();
            return true;
        }

        public Dictionary<string, object> ToBridgeSettings()
        {
            lock (Sync)
            {
                return new Dictionary<string, object>
                {
                    { "notifications", Notifications },
                    { "contestReminders", ContestReminders },
                    { "dailyReminders", DailyReminders },
                    { "dailyReminderTime", DailyReminderTime },
                    { "quietHours", QuietHours },
                    { "quietStart", QuietStart },
                    { "quietEnd", QuietEnd },
                    { "autoUpdateChecks", AutoUpdateChecks },
                    { "offlineSync", OfflineSync },
                    { "backgroundNotifications", BackgroundNotifications },
                    { "appLock", AppLock },
                    { "closedReminders", false },
                    { "startupOnLogin", StartupOnLogin },
                    { "startupMinimized", StartupMinimized },
                    { "minimizeToTray", MinimizeToTray },
                    { "widgetContent", "all" },
                    { "widgetSize", "medium" }
                };
            }
        }
    }

    public class OfflineCache
    {
        public readonly object Sync = new object();
        public string LastSync = "";
        public Dictionary<string, object> Data = new Dictionary<string, object>();

        public static string[] Keys = { "overview", "plan", "daily", "problems", "learning_paths", "learning_progress", "profile", "prefs", "weak_topics", "streak", "weekly_summary" };

        public static OfflineCache Load()
        {
            OfflineCache cache = new OfflineCache();
            try
            {
                if (!File.Exists(AppPaths.CacheFile)) return cache;
                Dictionary<string, object> root = Json.ToDict(File.ReadAllText(AppPaths.CacheFile, Encoding.UTF8));
                if (root == null) return cache;
                cache.LastSync = Json.Str(root, "lastSync");
                Dictionary<string, object> data = Json.AsDict(root.ContainsKey("data") ? root["data"] : null);
                if (data != null) cache.Data = data;
            }
            catch
            {
                cache = new OfflineCache();
            }
            return cache;
        }

        public void Save()
        {
            lock (Sync)
            {
                try
                {
                    Dictionary<string, object> root = new Dictionary<string, object>
                    {
                        { "lastSync", LastSync },
                        { "data", Data }
                    };
                    Directory.CreateDirectory(AppPaths.Local);
                    File.WriteAllText(AppPaths.CacheFile, Json.Serialize(root), new UTF8Encoding(false));
                }
                catch
                {
                }
            }
        }

        public void Clear()
        {
            lock (Sync)
            {
                LastSync = "";
                Data = new Dictionary<string, object>();
            }
            Save();
        }

        public bool HasData
        {
            get { lock (Sync) { return Data != null && Data.Count > 0; } }
        }
    }

    public class OfflineActionItem
    {
        public string Id = "";
        public string Type = "";
        public int ProblemId = 0;
        public string Title = "";
        public string Notes = "";
        public bool Bookmarked = false;
        public string BaseUpdatedAt = "";
        public string CreatedAt = "";
        public Dictionary<string, object> Payload = null;

        public Dictionary<string, object> ToPayload()
        {
            if (Payload != null) return new Dictionary<string, object>(Payload);
            Dictionary<string, object> payload = new Dictionary<string, object>
            {
                { "problem_id", ProblemId },
                { "base_updated_at", BaseUpdatedAt }
            };
            if (Type == "problem_notes") payload["personal_notes"] = Notes ?? "";
            else payload["is_bookmarked"] = Bookmarked;
            return payload;
        }

        public Dictionary<string, object> ToWire()
        {
            return new Dictionary<string, object>
            {
                { "id", Id },
                { "type", Type },
                { "payload", ToPayload() }
            };
        }

        public Dictionary<string, object> ToStorage()
        {
            return new Dictionary<string, object>
            {
                { "id", Id }, { "type", Type }, { "problemId", ProblemId }, { "title", Title },
                { "notes", Notes }, { "bookmarked", Bookmarked }, { "baseUpdatedAt", BaseUpdatedAt },
                { "createdAt", CreatedAt }, { "payload", Payload }
            };
        }

        public Dictionary<string, object> ToSummary()
        {
            string kind = Type == "problem_notes" ? " - note" : Type == "problem_bookmark" ? " - bookmark" : "";
            return new Dictionary<string, object>
            {
                { "id", Id }, { "type", Type },
                { "label", Title + kind }
            };
        }
    }

    public class OfflineQueue
    {
        public readonly object Sync = new object();
        public List<OfflineActionItem> Items = new List<OfflineActionItem>();

        public static OfflineQueue Load()
        {
            OfflineQueue queue = new OfflineQueue();
            try
            {
                if (!File.Exists(AppPaths.QueueFile)) return queue;
                object parsed = Json.Parse(File.ReadAllText(AppPaths.QueueFile, Encoding.UTF8));
                object[] rows = parsed as object[];
                if (rows == null)
                {
                    Dictionary<string, object> root = Json.AsDict(parsed);
                    rows = root != null && root.ContainsKey("items") ? Json.AsList(root["items"]) : null;
                }
                if (rows == null) return queue;
                foreach (object raw in rows)
                {
                    Dictionary<string, object> row = Json.AsDict(raw);
                    if (row == null) continue;
                    OfflineActionItem item = new OfflineActionItem
                    {
                        Id = Json.Str(row, "id"),
                        Type = Json.Str(row, "type"),
                        ProblemId = Json.Int(row, "problemId", 0),
                        Title = Json.Str(row, "title"),
                        Notes = Json.Str(row, "notes"),
                        Bookmarked = Json.Bool(row, "bookmarked", false),
                        BaseUpdatedAt = Json.Str(row, "baseUpdatedAt"),
                        CreatedAt = Json.Str(row, "createdAt"),
                        Payload = Json.AsDict(row.ContainsKey("payload") ? row["payload"] : null)
                    };
                    if (item.Id.Length > 0 && (item.ProblemId > 0 || item.Payload != null)) queue.Items.Add(item);
                }
            }
            catch
            {
                queue = new OfflineQueue();
            }
            return queue;
        }

        public void Save()
        {
            lock (Sync)
            {
                try
                {
                    List<object> rows = new List<object>();
                    foreach (OfflineActionItem item in Items) rows.Add(item.ToStorage());
                    Directory.CreateDirectory(AppPaths.Local);
                    File.WriteAllText(AppPaths.QueueFile, Json.Serialize(rows.ToArray()), new UTF8Encoding(false));
                }
                catch
                {
                }
            }
        }

        public int Count
        {
            get { lock (Sync) { return Items.Count; } }
        }

        public List<Dictionary<string, object>> Summaries()
        {
            lock (Sync)
            {
                List<Dictionary<string, object>> rows = new List<Dictionary<string, object>>();
                foreach (OfflineActionItem item in Items) rows.Add(item.ToSummary());
                return rows;
            }
        }

        public OfflineActionItem AddNote(int problemId, string title, string notes, string baseUpdatedAt)
        {
            return Upsert("problem_notes", problemId, title, notes, false, baseUpdatedAt);
        }

        public OfflineActionItem AddBookmark(int problemId, string title, bool bookmarked, string baseUpdatedAt)
        {
            return Upsert("problem_bookmark", problemId, title, "", bookmarked, baseUpdatedAt);
        }

        public OfflineActionItem AddRaw(string type, string title, Dictionary<string, object> payload)
        {
            lock (Sync)
            {
                OfflineActionItem item = new OfflineActionItem
                {
                    Id = Guid.NewGuid().ToString(),
                    Type = type ?? "",
                    Title = string.IsNullOrEmpty(title) ? "Offline change" : title,
                    Payload = payload ?? new Dictionary<string, object>(),
                    CreatedAt = DateTime.UtcNow.ToString("o")
                };
                Items.Add(item);
                Save();
                return item;
            }
        }

        private OfflineActionItem Upsert(string type, int problemId, string title, string notes, bool bookmarked, string baseUpdatedAt)
        {
            lock (Sync)
            {
                // One pending action per problem and type: a second edit replaces the first,
                // so the server never receives two competing payloads from this device.
                OfflineActionItem existing = Items.FirstOrDefault(i => i.Type == type && i.ProblemId == problemId);
                if (existing != null)
                {
                    existing.Notes = notes ?? "";
                    existing.Bookmarked = bookmarked;
                    existing.BaseUpdatedAt = baseUpdatedAt ?? "";
                    existing.Title = title ?? existing.Title;
                    existing.CreatedAt = DateTime.UtcNow.ToString("o");
                    Save();
                    return existing;
                }
                OfflineActionItem item = new OfflineActionItem
                {
                    Id = Guid.NewGuid().ToString(),
                    Type = type,
                    ProblemId = problemId,
                    Title = title ?? ("#" + problemId),
                    Notes = notes ?? "",
                    Bookmarked = bookmarked,
                    BaseUpdatedAt = baseUpdatedAt ?? "",
                    CreatedAt = DateTime.UtcNow.ToString("o")
                };
                Items.Add(item);
                Save();
                return item;
            }
        }

        public void Remove(string id)
        {
            lock (Sync)
            {
                Items.RemoveAll(i => i.Id == id);
                Save();
            }
        }
    }

    public class ApiResponse
    {
        public int Status;
        public string Body = "";
        public string Error = "";
        public bool Ok { get { return Status >= 200 && Status < 300; } }

        public Dictionary<string, object> JsonObject()
        {
            return Json.ToDict(Body);
        }
    }

    public class ApiClient
    {
        public static readonly string DefaultApiBase = "https://codepulse-api-chi.vercel.app/api";
        public string BaseUrl = DefaultApiBase;
        public bool SessionExpired = false;
        private readonly object tokenLock = new object();
        private string access = "";
        private string refresh = "";
        public event Action<string, string> TokensChanged;

        public ApiClient(string apiBase)
        {
            if (!string.IsNullOrWhiteSpace(apiBase)) BaseUrl = apiBase.TrimEnd('/');
            try
            {
                ServicePointManager.SecurityProtocol = (SecurityProtocolType)3072 | (SecurityProtocolType)768;
            }
            catch
            {
            }
        }

        public bool HasSession
        {
            get { lock (tokenLock) { return !string.IsNullOrEmpty(access); } }
        }

        public void SetTokens(string newAccess, string newRefresh)
        {
            lock (tokenLock)
            {
                bool changed = !string.Equals(access, newAccess, StringComparison.Ordinal);
                access = newAccess ?? "";
                if (!string.IsNullOrEmpty(newRefresh)) refresh = newRefresh;
                if (!string.IsNullOrEmpty(access)) SessionExpired = false;
                if (!changed) return;
            }
        }

        public void ClearSession()
        {
            lock (tokenLock)
            {
                access = "";
                refresh = "";
            }
        }

        private string CurrentAccess { get { lock (tokenLock) { return access; } } }
        private string CurrentRefresh { get { lock (tokenLock) { return refresh; } } }

        public ApiResponse Get(string path)
        {
            return Send("GET", path, null, true);
        }

        public ApiResponse Post(string path, object body)
        {
            return Send("POST", path, body, true);
        }

        public ApiResponse Patch(string path, object body)
        {
            return Send("PATCH", path, body, true);
        }

        private ApiResponse Send(string method, string path, object body, bool allowRefresh)
        {
            ApiResponse response = TrySend(method, path, body, CurrentAccess);
            if (response.Status == 401 && allowRefresh && !path.StartsWith("/token/", StringComparison.Ordinal))
            {
                if (RefreshTokens())
                {
                    response = TrySend(method, path, body, CurrentAccess);
                }
                if (response.Status == 401)
                {
                    SessionExpired = true;
                    ClearSession();
                    Action<string, string> handler = TokensChanged;
                    if (handler != null) handler("", "");
                }
            }
            return response;
        }

        private ApiResponse TrySend(string method, string path, object body, string token)
        {
            ApiResponse result = new ApiResponse();
            try
            {
                string url = path.StartsWith("http", StringComparison.OrdinalIgnoreCase) ? path : BaseUrl + (path.StartsWith("/") ? path : "/" + path);
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
                request.Method = method;
                request.Timeout = 20000;
                request.ReadWriteTimeout = 20000;
                request.UserAgent = "CODEPULSE-Desktop/1.2";
                request.AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate;
                request.Headers["Cache-Control"] = "no-cache";
                if (!string.IsNullOrEmpty(token)) request.Headers["Authorization"] = "Bearer " + token;
                if (body != null)
                {
                    byte[] payload = Encoding.UTF8.GetBytes(Json.Serialize(body));
                    request.ContentType = "application/json";
                    request.ContentLength = payload.Length;
                    using (Stream stream = request.GetRequestStream()) stream.Write(payload, 0, payload.Length);
                }
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                using (Stream stream = response.GetResponseStream())
                using (StreamReader reader = new StreamReader(stream, Encoding.UTF8))
                {
                    result.Status = (int)response.StatusCode;
                    result.Body = reader.ReadToEnd();
                }
            }
            catch (WebException ex)
            {
                HttpWebResponse response = ex.Response as HttpWebResponse;
                if (response != null)
                {
                    try
                    {
                        using (response)
                        using (Stream stream = response.GetResponseStream())
                        using (StreamReader reader = new StreamReader(stream, Encoding.UTF8))
                        {
                            result.Status = (int)response.StatusCode;
                            result.Body = reader.ReadToEnd();
                        }
                    }
                    catch
                    {
                        result.Status = 0;
                        result.Error = "The CODEPULSE server could not be reached.";
                    }
                }
                else
                {
                    result.Status = 0;
                    result.Error = "The CODEPULSE server could not be reached.";
                }
            }
            catch (Exception ex)
            {
                result.Status = 0;
                result.Error = ex.Message;
            }
            return result;
        }

        private bool RefreshTokens()
        {
            string token = CurrentRefresh;
            if (string.IsNullOrEmpty(token)) return false;
            ApiResponse response = TrySend("POST", "/token/refresh/", new Dictionary<string, object> { { "refresh", token } }, "");
            if (!response.Ok) return false;
            Dictionary<string, object> data = response.JsonObject();
            string newAccess = Json.Str(data, "access");
            string newRefresh = Json.Str(data, "refresh");
            if (newAccess.Length == 0) return false;
            lock (tokenLock)
            {
                access = newAccess;
                if (newRefresh.Length > 0) refresh = newRefresh;
                SessionExpired = false;
            }
            Action<string, string> handler = TokensChanged;
            if (handler != null) handler(newAccess, string.IsNullOrEmpty(newRefresh) ? token : newRefresh);
            return true;
        }
    }

    public class NativeNotification
    {
        public int Id;
        public string Kind = "";
        public string Title = "";
        public string Message = "";
        public string Route = "/";
        public string Tag = "";
    }

    public static class NotificationRouter
    {
        public static string Route(string kind, string title, string url)
        {
            if (!string.IsNullOrWhiteSpace(url))
            {
                string clean = url.Trim();
                if (!clean.StartsWith("/")) clean = "/" + clean;
                if (!clean.StartsWith("//")) return clean;
            }
            switch ((kind ?? "").ToLowerInvariant())
            {
                case "contest": return "/contests";
                case "daily": return "/daily";
                case "review": return "/reviews";
                case "goal": return "/goals";
                case "learning": return "/learning";
                case "team": return "/teams";
                case "achievement": return "/profile/trophies";
                default: return "/settings?tab=notifications";
            }
        }

        public static string Category(string kind, string url)
        {
            string path = (url ?? "").ToLowerInvariant();
            int query = path.IndexOf('?');
            if (query >= 0) path = path.Substring(0, query);
            if (path.StartsWith("/contests")) return "competition";
            if (path.StartsWith("/battles")) return "competition";
            if (path.StartsWith("/friends")) return "competition";
            if (path.StartsWith("/teams")) return "team";
            if (path.StartsWith("/learning")) return "learning";
            if (path.StartsWith("/profile/trophies")) return "achievements";
            if (path.StartsWith("/settings")) return "account";
            switch ((kind ?? "").ToLowerInvariant())
            {
                case "contest": return "competition";
                case "daily":
                case "review":
                case "goal": return "daily";
                case "learning": return "learning";
                case "team": return "team";
                case "achievement": return "achievements";
                case "sync":
                case "account": return "account";
                default: return null;
            }
        }

        public static bool IsContestUrl(string url)
        {
            return (url ?? "").ToLowerInvariant().StartsWith("/contests");
        }
    }

    public class NotificationService
    {
        private readonly AppSettings settings;
        private readonly ApiClient api;
        private readonly Action<NativeNotification> onNotify;
        private Dictionary<string, object> prefs;
        private DateTime prefsFetchedUtc = DateTime.MinValue;

        public NotificationService(AppSettings settings, ApiClient api, Action<NativeNotification> onNotify)
        {
            this.settings = settings;
            this.api = api;
            this.onNotify = onNotify;
        }

        private static DateTime? ParseUtc(string value)
        {
            DateTimeOffset parsed;
            if (string.IsNullOrWhiteSpace(value)) return null;
            if (!DateTimeOffset.TryParse(value, CultureInfo.InvariantCulture, DateTimeStyles.AssumeUniversal, out parsed)) return null;
            return parsed.UtcDateTime;
        }

        public string Poll()
        {
            if (!api.HasSession) return null;
            if (api.SessionExpired) return "Session expired. Sign in again.";
            try
            {
                if (prefs == null || DateTime.UtcNow - prefsFetchedUtc > TimeSpan.FromMinutes(5))
                {
                    ApiResponse prefsResponse = api.Get("/notifications/preferences/");
                    if (!prefsResponse.Ok) return prefsResponse.Status == 0 ? "Cannot reach the CODEPULSE server." : "Could not read notification preferences (" + prefsResponse.Status + ").";
                    prefs = prefsResponse.JsonObject() ?? new Dictionary<string, object>();
                    prefsFetchedUtc = DateTime.UtcNow;
                }
                Dictionary<string, object> prefsCopy = prefs;
                bool notificationsOn;
                string time;
                string lastPoll;
                lock (settings.Sync)
                {
                    notificationsOn = settings.Notifications;
                    time = settings.DailyReminderTime;
                    lastPoll = settings.LastPollAt;
                }
                if (!Json.Bool(prefsCopy, "in_app", true)) return null;

                List<NativeNotification> pendingNotifications = new List<NativeNotification>();
                DateTime nowUtc = DateTime.UtcNow;

                ApiResponse listResponse = api.Get("/notifications/?page_size=20&ordering=-created_at");
                if (!listResponse.Ok)
                {
                    if (listResponse.Status == 0) return "Cannot reach the CODEPULSE server.";
                    if (listResponse.Status == 401) return "Session expired. Sign in again.";
                    return "Could not load notifications (" + listResponse.Status + ").";
                }
                Dictionary<string, object> page = listResponse.JsonObject() ?? new Dictionary<string, object>();
                object[] rows = Json.AsList(page.ContainsKey("results") ? page["results"] : null) ?? new object[0];
                List<Dictionary<string, object>> items = new List<Dictionary<string, object>>();
                foreach (object raw in rows) { Dictionary<string, object> row = Json.AsDict(raw); if (row != null) items.Add(row); }
                items.Sort(delegate(Dictionary<string, object> a, Dictionary<string, object> b)
                {
                    DateTime? da = ParseUtc(Json.Str(a, "created_at"));
                    DateTime? db = ParseUtc(Json.Str(b, "created_at"));
                    return (da ?? DateTime.MinValue).CompareTo(db ?? DateTime.MinValue);
                });

                DateTime? baseline = ParseUtc(lastPoll);
                bool firstPoll = baseline == null;
                lock (settings.Sync)
                {
                    foreach (Dictionary<string, object> item in items)
                    {
                        int id = Json.Int(item, "id", 0);
                        if (id <= 0 || settings.SeenNotificationIds.Contains(id)) continue;
                        string kind = Json.Str(item, "kind");
                        string title = Json.Str(item, "title");
                        string message = Json.Str(item, "message");
                        string url = Json.Str(item, "url");
                        MarkSeenLocked(id);
                        if (firstPoll) continue;
                        if (!notificationsOn) continue;
                        string category = NotificationRouter.Category(kind, url);
                        if (category != null && !Json.Bool(prefsCopy, category, true)) continue;
                        if (category == "competition" && NotificationRouter.IsContestUrl(url) && !settings.ContestReminders) continue;
                        if ((category == "daily" || kind == "daily" || kind == "review" || kind == "goal") && !settings.DailyReminders) continue;
                        if (InQuietHours(prefsCopy, kind)) continue;
                        pendingNotifications.Add(new NativeNotification
                        {
                            Id = id, Kind = kind, Title = title, Message = message,
                            Route = NotificationRouter.Route(kind, title, url),
                            Tag = "codepulse-" + id.ToString(CultureInfo.InvariantCulture)
                        });
                    }
                    settings.LastPollAt = nowUtc.ToString("o");
                }

                if (notificationsOn && Json.Bool(prefsCopy, "competition", true) && !InQuietHours(prefsCopy, "contest"))
                {
                    lock (settings.Sync)
                    {
                        if (settings.ContestReminders)
                        {
                            List<KeyValuePair<string, Dictionary<string, object>>> contestItems = new List<KeyValuePair<string, Dictionary<string, object>>>();
                            foreach (string contestEndpoint in new[] { "/contests/upcoming/", "/contests/platform-upcoming/" })
                            {
                                ApiResponse contestResponse = api.Get(contestEndpoint);
                                if (!contestResponse.Ok) continue;
                                object[] contests = Json.AsList(Json.Parse(contestResponse.Body)) ?? new object[0];
                                string contestSource = contestEndpoint.IndexOf("platform", StringComparison.Ordinal) >= 0 ? "platform" : "saved";
                                foreach (object raw in contests)
                                {
                                    Dictionary<string, object> row = Json.AsDict(raw);
                                    if (row != null) contestItems.Add(new KeyValuePair<string, Dictionary<string, object>>(contestSource, row));
                                }
                            }
                            foreach (KeyValuePair<string, Dictionary<string, object>> contestItem in contestItems)
                            {
                                Dictionary<string, object> contest = contestItem.Value;
                                {
                                    DateTime? start = ParseUtc(Json.Str(contest, "start_at"));
                                    if (start == null) continue;
                                    TimeSpan until = start.Value - nowUtc;
                                    if (until <= TimeSpan.Zero || until > TimeSpan.FromDays(1)) continue;
                                    // Only one reminder per contest poll: the nearest pending window.
                                    // Windows: one day, three hours, then the existing twenty minutes.
                                    int window = until <= TimeSpan.FromMinutes(20) ? 2
                                        : until <= TimeSpan.FromHours(3) ? 1
                                        : 0;
                                    int id = Json.Int(contest, "id", 0);
                                    string key = "contest:" + contestItem.Key + ":" + id.ToString(CultureInfo.InvariantCulture) + ":" + start.Value.ToString("o");
                                    string windowKey = key + (window == 0 ? ":1d" : window == 1 ? ":3h" : "");
                                    if (settings.SeenContestKeys.Contains(windowKey)) continue;
                                    settings.SeenContestKeys.Add(windowKey);
                                    if (settings.SeenContestKeys.Count > 300) settings.SeenContestKeys.RemoveAt(0);
                                    string title;
                                    string message;
                                    if (window == 2)
                                    {
                                        title = "Contest starting soon";
                                        message = Json.Str(contest, "name") + " starts in " + Math.Max(1, (int)Math.Round(until.TotalMinutes)) + " minutes.";
                                    }
                                    else if (window == 1)
                                    {
                                        int hours = Math.Max(1, (int)Math.Round(until.TotalHours));
                                        title = "Contest reminder";
                                        message = Json.Str(contest, "name") + " starts in about " + hours.ToString(CultureInfo.InvariantCulture) + (hours == 1 ? " hour." : " hours.");
                                    }
                                    else
                                    {
                                        title = "Contest reminder";
                                        message = Json.Str(contest, "name") + " starts in about 1 day.";
                                    }
                                    pendingNotifications.Add(new NativeNotification
                                    {
                                        Title = title,
                                        Message = message,
                                        Kind = "contest", Route = "/contests", Tag = "codepulse-contest-" + id.ToString(CultureInfo.InvariantCulture) + "-" + window.ToString(CultureInfo.InvariantCulture)
                                    });
                                }
                            }
                        }
                    }
                }

                if (notificationsOn && settings.DailyReminders && Json.Bool(prefsCopy, "daily", true))
                {
                    string[] parts = time.Split(':');
                    int hour = int.Parse(parts[0], CultureInfo.InvariantCulture);
                    int minute = int.Parse(parts[1], CultureInfo.InvariantCulture);
                    DateTime localNow = DateTime.Now;
                    string today = localNow.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture);
                    bool due = localNow.Hour > hour || (localNow.Hour == hour && localNow.Minute >= minute);
                    lock (settings.Sync)
                    {
                        if (due && settings.LastDailyReminderDate != today && !InQuietHours(prefsCopy, "daily"))
                        {
                            settings.LastDailyReminderDate = today;
                            pendingNotifications.Add(new NativeNotification
                            {
                                Title = "Daily practice", Message = "Your daily practice is ready.",
                                Kind = "daily", Route = "/daily", Tag = "codepulse-daily"
                            });
                        }
                    }
                }

                settings.Save();
                foreach (NativeNotification notification in pendingNotifications) onNotify(notification);
                return null;
            }
            catch (Exception ex)
            {
                return ex.Message;
            }
        }

        private void MarkSeenLocked(int id)
        {
            settings.SeenNotificationIds.Add(id);
            if (settings.SeenNotificationIds.Count > 500) settings.SeenNotificationIds.RemoveAt(0);
        }

        private bool InQuietHours(Dictionary<string, object> prefs, string kind)
        {
            if (kind == "account" || kind == "system") return false;
            if (settings.InLocalQuietHours()) return true;
            if (!prefs.ContainsKey("quiet_start") || !prefs.ContainsKey("quiet_end")) return false;
            if (prefs["quiet_start"] == null || prefs["quiet_end"] == null) return false;
            int start = Json.Int(prefs, "quiet_start", -1);
            int end = Json.Int(prefs, "quiet_end", -1);
            if (start < 0 || end < 0 || start == end) return false;
            int hour = DateTime.Now.Hour;
            if (start < end) return hour >= start && hour < end;
            return hour >= start || hour < end;
        }
    }

    public class UpdateInfo
    {
        public bool Available = false;
        public bool Checked = false;
        public string Latest = "";
        public bool Mandatory = false;
        public string Notes = "";
        public string ReleaseDate = "";
        public string DownloadUrl = "";
        public long Size = 0;
        public string Sha256 = "";
        public string Error = "";
    }

    public class UpdateException : Exception
    {
        public UpdateException(string message) : base(message) { }
    }

    public static class UpdateService
    {
        public const int MaxManifestBytes = 262144;
        public const long MaxInstallerBytes = 250L * 1024 * 1024;

        public static UpdateInfo Check(string siteBase, string currentVersion)
        {
            UpdateInfo info = new UpdateInfo();
            string manifestUrl = siteBase.TrimEnd('/') + "/downloads/update.json";
            string body;
            try
            {
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(manifestUrl);
                request.Method = "GET";
                request.Timeout = 15000;
                request.ReadWriteTimeout = 15000;
                request.UserAgent = "CODEPULSE-Desktop/1.2";
                request.Headers["Cache-Control"] = "no-cache";
                request.AutomaticDecompression = DecompressionMethods.GZip | DecompressionMethods.Deflate;
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                using (Stream stream = response.GetResponseStream())
                {
                    if ((int)response.StatusCode != 200) throw new UpdateException("The update server answered with status " + (int)response.StatusCode + ".");
                    using (MemoryStream memory = new MemoryStream())
                    {
                        byte[] buffer = new byte[8192];
                        int read;
                        while ((read = stream.Read(buffer, 0, buffer.Length)) > 0)
                        {
                            memory.Write(buffer, 0, read);
                            if (memory.Length > MaxManifestBytes) throw new UpdateException("The update manifest is too large.");
                        }
                        body = Encoding.UTF8.GetString(memory.ToArray());
                    }
                }
            }
            catch (UpdateException)
            {
                throw;
            }
            catch (WebException ex)
            {
                throw new UpdateException("Could not download the update manifest: " + ex.Message);
            }
            catch (Exception ex)
            {
                throw new UpdateException("Could not read the update manifest: " + ex.Message);
            }
            return ParseManifest(body, siteBase, currentVersion);
        }

        public static UpdateInfo ParseManifest(string body, string siteBase, string currentVersion)
        {
            Dictionary<string, object> root;
            try { root = Json.ToDict(body); } catch { root = null; }
            if (root == null) throw new UpdateException("The update manifest is not valid JSON.");
            string latest = Json.Str(root, "latest_version");
            if (latest.Length == 0) latest = Json.Str(root, "version");
            if (!VersionUtil.IsValid(latest)) throw new UpdateException("The update manifest has an invalid version.");
            string minSupported = Json.Str(root, "min_supported_version");
            if (minSupported.Length == 0) minSupported = "0.0.0";
            if (!VersionUtil.IsValid(minSupported)) throw new UpdateException("The update manifest has an invalid minimum version.");
            string notes = Json.Str(root, "release_notes");
            string releaseDate = Json.Str(root, "release_date");
            bool mandatory = Json.Bool(root, "mandatory", false);
            object[] packages = Json.AsList(root.ContainsKey("packages") ? root["packages"] : null);
            if (packages == null || packages.Length == 0) throw new UpdateException("The update manifest lists no packages.");
            Dictionary<string, object> match = null;
            foreach (object raw in packages)
            {
                Dictionary<string, object> package = Json.AsDict(raw);
                if (package == null) continue;
                string platform = Json.Str(package, "platform");
                string arch = Json.Str(package, "architecture");
                if (platform == "windows" && (arch == "x64" || arch == "amd64" || arch == "x86_64")) { match = package; break; }
            }
            if (match == null) throw new UpdateException("The update manifest has no Windows x64 package.");
            string url = Json.Str(match, "download_url");
            if (!SiteUtil.IsAllowedUpdateUrl(url, siteBase)) throw new UpdateException("The update manifest has an unsafe download URL.");
            long size = Json.Long(match, "size", 0);
            if (size <= 0 || size > MaxInstallerBytes) throw new UpdateException("The update manifest has an invalid file size.");
            string sha = Json.Str(match, "sha256").ToLowerInvariant();
            if (sha.Length != 64) throw new UpdateException("The update manifest has an invalid SHA-256 checksum.");
            foreach (char c in sha) if (!((c >= '0' && c <= '9') || (c >= 'a' && c <= 'f'))) throw new UpdateException("The update manifest has an invalid SHA-256 checksum.");
            bool packageMandatory = Json.Bool(match, "mandatory", false);

            UpdateInfo info = new UpdateInfo();
            info.Checked = true;
            info.Latest = latest;
            info.Notes = notes;
            info.ReleaseDate = releaseDate;
            info.DownloadUrl = url;
            info.Size = size;
            info.Sha256 = sha;
            info.Available = VersionUtil.Compare(latest, currentVersion) > 0;
            info.Mandatory = mandatory || packageMandatory || VersionUtil.Compare(currentVersion, minSupported) < 0;
            if (VersionUtil.Compare(latest, currentVersion) < 0 && VersionUtil.Compare(currentVersion, minSupported) < 0)
            {
                throw new UpdateException("This version of CODEPULSE is no longer supported, but the manifest has no valid update for it.");
            }
            return info;
        }
    }

    public static class UpdateDownloader
    {
        public static string Sha256File(string path)
        {
            using (FileStream stream = File.OpenRead(path))
            using (SHA256 sha = SHA256.Create())
            {
                byte[] hash = sha.ComputeHash(stream);
                StringBuilder builder = new StringBuilder();
                foreach (byte b in hash) builder.Append(b.ToString("x2", CultureInfo.InvariantCulture));
                return builder.ToString();
            }
        }

        public static void Download(string url, string destination, long expectedSize, string expectedSha256, Action<long, long> progress, Func<bool> cancelled)
        {
            string temp = destination + ".part";
            Directory.CreateDirectory(Path.GetDirectoryName(destination));
            try
            {
                if (File.Exists(temp)) File.Delete(temp);
                HttpWebRequest request = (HttpWebRequest)WebRequest.Create(url);
                request.Method = "GET";
                request.Timeout = 30000;
                request.ReadWriteTimeout = 30000;
                request.UserAgent = "CODEPULSE-Desktop/1.2";
                request.AllowAutoRedirect = true;
                using (HttpWebResponse response = (HttpWebResponse)request.GetResponse())
                using (Stream input = response.GetResponseStream())
                using (FileStream output = new FileStream(temp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                using (SHA256 sha = SHA256.Create())
                {
                    if ((int)response.StatusCode != 200) throw new UpdateException("The download server answered with status " + (int)response.StatusCode + ".");
                    if (response.ContentLength > 0 && response.ContentLength != expectedSize) throw new UpdateException("The download size does not match the manifest.");
                    byte[] buffer = new byte[65536];
                    long total = 0;
                    DateTime lastReport = DateTime.MinValue;
                    int read;
                    while ((read = input.Read(buffer, 0, buffer.Length)) > 0)
                    {
                        if (cancelled != null && cancelled()) throw new UpdateException("The update download was cancelled.");
                        total += read;
                        if (total > expectedSize) throw new UpdateException("The download is larger than the manifest states.");
                        output.Write(buffer, 0, read);
                        sha.TransformBlock(buffer, 0, read, null, 0);
                        if (progress != null && (DateTime.UtcNow - lastReport).TotalMilliseconds > 150)
                        {
                            lastReport = DateTime.UtcNow;
                            progress(total, expectedSize);
                        }
                    }
                    sha.TransformFinalBlock(new byte[0], 0, 0);
                    output.Flush();
                    output.Close();
                    if (total != expectedSize) throw new UpdateException("The download is incomplete (" + total + " of " + expectedSize + " bytes).");
                    StringBuilder builder = new StringBuilder();
                    foreach (byte b in sha.Hash) builder.Append(b.ToString("x2", CultureInfo.InvariantCulture));
                    string actual = builder.ToString();
                    if (!string.Equals(actual, expectedSha256, StringComparison.OrdinalIgnoreCase))
                    {
                        throw new UpdateException("The SHA-256 checksum does not match. The file was deleted and was not run.");
                    }
                    if (progress != null) progress(total, expectedSize);
                    if (File.Exists(destination)) File.Delete(destination);
                    File.Move(temp, destination);
                }
            }
            catch
            {
                try { if (File.Exists(temp)) File.Delete(temp); } catch { }
                throw;
            }
        }
    }

    public class SyncResult
    {
        public bool Success = false;
        public List<string> Conflicts = new List<string>();
        public string Error = "";
        public string LastSyncAt = "";
        public bool SessionExpired = false;
    }

    public class OfflineSyncer
    {
        private readonly ApiClient api;
        private readonly OfflineCache cache;
        private readonly OfflineQueue queue;

        public OfflineSyncer(ApiClient api, OfflineCache cache, OfflineQueue queue)
        {
            this.api = api;
            this.cache = cache;
            this.queue = queue;
        }

        public SyncResult Sync()
        {
            SyncResult result = new SyncResult();
            if (api.SessionExpired)
            {
                result.Error = "Session expired. Sign in again.";
                result.SessionExpired = true;
                return result;
            }
            if (!api.HasSession)
            {
                result.Error = "Sign in to CODEPULSE to sync.";
                return result;
            }

            List<OfflineActionItem> pending;
            lock (queue.Sync) pending = new List<OfflineActionItem>(queue.Items);
            if (pending.Count > 0)
            {
                for (int offset = 0; offset < pending.Count; offset += 50)
                {
                    List<OfflineActionItem> batch = pending.Skip(offset).Take(50).ToList();
                    List<object> wire = new List<object>();
                    foreach (OfflineActionItem item in batch) wire.Add(item.ToWire());
                    ApiResponse response = api.Post("/offline/sync/", new Dictionary<string, object> { { "actions", wire.ToArray() } });
                    if (response.Status == 0)
                    {
                        result.Error = "Cannot reach the CODEPULSE server. Your changes stay in the queue.";
                        return result;
                    }
                    if (response.Status == 401)
                    {
                        result.Error = "Session expired. Sign in again.";
                        result.SessionExpired = true;
                        return result;
                    }
                    if (!response.Ok)
                    {
                        result.Error = "Server refused the offline actions (" + response.Status + ").";
                        return result;
                    }
                    Dictionary<string, object> body = response.JsonObject() ?? new Dictionary<string, object>();
                    object[] rows = Json.AsList(body.ContainsKey("results") ? body["results"] : null) ?? new object[0];
                    Dictionary<string, OfflineActionItem> byId = new Dictionary<string, OfflineActionItem>();
                    foreach (OfflineActionItem item in batch) byId[item.Id] = item;
                    foreach (object raw in rows)
                    {
                        Dictionary<string, object> row = Json.AsDict(raw);
                        if (row == null) continue;
                        string id = Json.Str(row, "id");
                        string status = Json.Str(row, "status");
                        OfflineActionItem item;
                        if (!byId.TryGetValue(id, out item)) continue;
                        Dictionary<string, object> server = Json.AsDict(row.ContainsKey("server") ? row["server"] : null);
                        if (server != null) MergeServerProblem(server);
                        if (status == "conflict")
                        {
                            result.Conflicts.Add(item.Title);
                            queue.Remove(id);
                        }
                        else if (status == "applied" || status == "duplicate")
                        {
                            queue.Remove(id);
                        }
                        else if (status == "not_found")
                        {
                            result.Conflicts.Add(item.Title + " (removed on the server)");
                            queue.Remove(id);
                        }
                        else
                        {
                            result.Error = "The server rejected one offline action: " + Json.Str(row, "detail");
                            queue.Remove(id);
                        }
                    }
                }
            }

            Dictionary<string, string> requests = new Dictionary<string, string>
            {
                { "overview", "/overview/" },
                { "plan", "/plan/" },
                { "daily", "/daily/" },
                { "problems", "/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at" },
                { "learning_paths", "/learning/paths/" },
                { "learning_progress", "/learning/progress/" },
                { "profile", "/auth/profile/" },
                { "prefs", "/notifications/preferences/" },
                { "weak_topics", "/analytics/weak-topics/" },
                { "streak", "/analytics/streak/" },
                { "weekly_summary", "/analytics/weekly-summary/" }
            };
            Dictionary<string, object> fresh = new Dictionary<string, object>();
            foreach (KeyValuePair<string, string> pair in requests)
            {
                ApiResponse response = api.Get(pair.Value);
                if (response.Status == 0)
                {
                    result.Error = "Cannot reach the CODEPULSE server. Cached data is unchanged.";
                    return result;
                }
                if (response.Status == 401)
                {
                    result.Error = "Session expired. Sign in again.";
                    result.SessionExpired = true;
                    return result;
                }
                if (!response.Ok)
                {
                    result.Error = "Could not refresh " + pair.Key + " (" + response.Status + "). Cached data is unchanged.";
                    return result;
                }
                object parsed = null;
                try { parsed = Json.Parse(response.Body); } catch { parsed = null; }
                if (parsed == null)
                {
                    result.Error = "The server sent invalid data for " + pair.Key + ". Cached data is unchanged.";
                    return result;
                }
                fresh[pair.Key] = parsed;
            }
            string stamp = DateTime.UtcNow.ToString("o");
            lock (cache.Sync)
            {
                cache.Data = fresh;
                cache.LastSync = stamp;
            }
            cache.Save();
            result.Success = true;
            result.LastSyncAt = stamp;
            return result;
        }

        private void MergeServerProblem(Dictionary<string, object> server)
        {
            int id = Json.Int(server, "id", 0);
            if (id <= 0) return;
            lock (cache.Sync)
            {
                Dictionary<string, object> page = Json.AsDict(cache.Data.ContainsKey("problems") ? cache.Data["problems"] : null);
                if (page == null) return;
                object[] results = Json.AsList(page.ContainsKey("results") ? page["results"] : null);
                if (results == null) return;
                for (int i = 0; i < results.Length; i++)
                {
                    Dictionary<string, object> row = Json.AsDict(results[i]);
                    if (row != null && Json.Int(row, "id", 0) == id) { results[i] = server; break; }
                }
            }
        }
    }

    public static class OfflineWeb
    {
        private static readonly Dictionary<string, string> CachePaths = new Dictionary<string, string>
        {
            { "overview", "/overview/" },
            { "plan", "/plan/" },
            { "daily", "/daily/" },
            { "problems", "/problems/?is_bookmarked=true&page_size=100&ordering=-updated_at" },
            { "learning_paths", "/learning/paths/" },
            { "learning_progress", "/learning/progress/" },
            { "profile", "/auth/profile/" },
            { "prefs", "/notifications/preferences/" },
            { "weak_topics", "/analytics/weak-topics/" },
            { "streak", "/analytics/streak/" },
            { "weekly_summary", "/analytics/weekly-summary/" }
        };

        public static string BuildSyncScript(OfflineCache cache)
        {
            Dictionary<string, object> data;
            string stamp;
            lock (cache.Sync)
            {
                data = new Dictionary<string, object>(cache.Data ?? new Dictionary<string, object>());
                stamp = cache.LastSync ?? "";
            }
            if (stamp.Length == 0) return "";
            Dictionary<string, object> incoming = new Dictionary<string, object>();
            foreach (KeyValuePair<string, string> pair in CachePaths)
            {
                if (!data.ContainsKey(pair.Key)) continue;
                incoming[pair.Value] = new Dictionary<string, object>
                {
                    { "data", data[pair.Key] },
                    { "savedAt", stamp }
                };
            }
            if (incoming.Count == 0) return "";
            string json = Json.Serialize(incoming).Replace("</", "<\\/").Replace("\u2028", "\\u2028").Replace("\u2029", "\\u2029");
            return "(function(){try{var incoming=" + json
                + ";var cache={};try{cache=JSON.parse(localStorage.getItem('codepulse_api_cache_v1')||'{}')||{};}catch(e){}for(var k in incoming){if(Object.prototype.hasOwnProperty.call(incoming,k))cache[k]=incoming[k];}localStorage.setItem('codepulse_api_cache_v1',JSON.stringify(cache));if(navigator.onLine===false){window.dispatchEvent(new CustomEvent('codepulse:offline-change',{detail:{offline:true,lastSyncAt:" + Json.JsLiteral(stamp) + "}}));}}catch(e){}})();";
        }

        public static string ClearScript()
        {
            return "try{localStorage.removeItem('codepulse_api_cache_v1');}catch(e){}";
        }
    }

    /** Optional Windows Hello (fingerprint, face, or PIN) lock for the app window. */
    public static class WindowsHello
    {
        private static readonly object HelloSync = new object();
        private static bool cachedAvailable;
        private static DateTime cachedAt = DateTime.MinValue;

        private const string Script = @"param([string]$Message = '', [switch]$CheckOnly)
try {
  Add-Type -AssemblyName System.Runtime.WindowsRuntime
  $null = [Windows.Security.Credentials.UI.UserConsentVerifier, Windows.Security, ContentType=WindowsRuntime]
  if ($CheckOnly) {
    $null = [Windows.Security.Credentials.UI.UserConsentVerifierAvailability, Windows.Security, ContentType=WindowsRuntime]
    $type = [Windows.Security.Credentials.UI.UserConsentVerifierAvailability]
    $op = [Windows.Security.Credentials.UI.UserConsentVerifier]::CheckAvailabilityAsync()
  } else {
    $null = [Windows.Security.Credentials.UI.UserConsentVerificationResult, Windows.Security, ContentType=WindowsRuntime]
    $type = [Windows.Security.Credentials.UI.UserConsentVerificationResult]
    $op = [Windows.Security.Credentials.UI.UserConsentVerifier]::RequestVerificationAsync($Message)
  }
  $asTask = [System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
  $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
  $task.Wait()
  Write-Output $task.Result
} catch { Write-Output 'Error' }
";

        private static string ScriptPath()
        {
            string path = Path.Combine(AppPaths.Local, "windows-hello.ps1");
            try
            {
                Directory.CreateDirectory(AppPaths.Local);
                if (!File.Exists(path) || File.ReadAllText(path, Encoding.UTF8) != Script)
                {
                    File.WriteAllText(path, Script, new UTF8Encoding(false));
                }
            }
            catch
            {
            }
            return path;
        }

        private static string Run(bool checkOnly, string message)
        {
            try
            {
                string script = ScriptPath();
                string args = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \"" + script + "\"";
                if (checkOnly) args += " -CheckOnly";
                else args += " -Message '" + (message ?? "").Replace("'", "''") + "'";
                System.Diagnostics.ProcessStartInfo info = new System.Diagnostics.ProcessStartInfo("powershell.exe", args)
                {
                    UseShellExecute = false,
                    RedirectStandardOutput = true,
                    CreateNoWindow = true
                };
                using (System.Diagnostics.Process process = System.Diagnostics.Process.Start(info))
                {
                    if (process == null) return "Error";
                    string output = process.StandardOutput.ReadToEnd();
                    process.WaitForExit(120000);
                    return output.Trim();
                }
            }
            catch
            {
                return "Error";
            }
        }

        public static bool IsAvailable()
        {
            lock (HelloSync)
            {
                if (cachedAt != DateTime.MinValue && (DateTime.UtcNow - cachedAt).TotalSeconds < 60) return cachedAvailable;
                cachedAvailable = Run(true, "") == "Available";
                cachedAt = DateTime.UtcNow;
                return cachedAvailable;
            }
        }

        public static bool Verify(string message)
        {
            bool verified = Run(false, message) == "Verified";
            if (verified)
            {
                lock (HelloSync)
                {
                    cachedAvailable = true;
                    cachedAt = DateTime.UtcNow;
                }
            }
            return verified;
        }
    }
}
