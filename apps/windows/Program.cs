using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.NetworkInformation;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace CodePulse
{
    static class Program
    {
        public const string DefaultUrl = "https://codepulse-app-ten.vercel.app";
        public const string DefaultApiBase = "https://codepulse-api-chi.vercel.app/api";
        public const string AppVersion = "1.3.0";
        public const string RunKey = @"Software\Microsoft\Windows\CurrentVersion\Run";
        public const string RunValue = "CODEPULSE";

        public static EventWaitHandle ShowEventSignal;
        private static Mutex instanceMutex;

        [STAThread]
        static void Main(string[] args)
        {
            string url = Environment.GetEnvironmentVariable("CODEPULSE_URL");
            if (string.IsNullOrWhiteSpace(url)) url = DefaultUrl;
            string startPath = "";
            bool startup = false;
            foreach (string arg in args)
            {
                if (arg.StartsWith("--url=", StringComparison.OrdinalIgnoreCase)) url = arg.Substring(6);
                else if (arg == "--startup") startup = true;
                else if (arg.StartsWith("--open=", StringComparison.OrdinalIgnoreCase)) startPath = arg.Substring(7);
                else if (arg.StartsWith("codepulse://", StringComparison.OrdinalIgnoreCase)) startPath = ParseDeepLink(arg);
            }
            AppPaths.Init();
            bool created;
            instanceMutex = new Mutex(true, "Local\\CODEPULSE.Desktop", out created);
            ShowEventSignal = new EventWaitHandle(false, EventResetMode.AutoReset, "Local\\CODEPULSE.Show");
            if (!created)
            {
                if (!string.IsNullOrEmpty(startPath))
                {
                    try { File.WriteAllText(Path.Combine(AppPaths.Local, "pending-nav.txt"), startPath); } catch { }
                }
                try { ShowEventSignal.Set(); } catch { }
                return;
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm(url.Trim(), startPath, startup));
        }

        public static string ParseDeepLink(string uri)
        {
            try
            {
                Uri parsed = new Uri(uri);
                string query = parsed.Query ?? "";
                foreach (string part in query.TrimStart('?').Split('&'))
                {
                    string[] pair = part.Split(new[] { '=' }, 2);
                    if (pair.Length == 2 && pair[0] == "path") return Uri.UnescapeDataString(pair[1]);
                }
                string host = parsed.Host;
                if (!string.IsNullOrEmpty(host) && host != "open") return "/" + host + parsed.AbsolutePath;
                if (parsed.AbsolutePath.Length > 1) return parsed.AbsolutePath;
            }
            catch
            {
            }
            return "";
        }

        public static void ApplyStartup(bool enabled)
        {
            try
            {
                using (RegistryKey key = Registry.CurrentUser.CreateSubKey(RunKey))
                {
                    if (key == null) return;
                    if (enabled) key.SetValue(RunValue, "\"" + Application.ExecutablePath + "\" --startup");
                    else key.DeleteValue(RunValue, false);
                }
            }
            catch
            {
            }
        }
    }

    public class UpdateDialog : Form
    {
        public bool StartDownload = false;
        private readonly bool mandatory;

        public UpdateDialog(UpdateInfo info, string currentVersion, bool mandatoryUpdate)
        {
            mandatory = mandatoryUpdate;
            Text = "CODEPULSE update";
            Width = 560;
            Height = 440;
            MinimumSize = new Size(460, 360);
            StartPosition = FormStartPosition.CenterParent;
            BackColor = Color.FromArgb(8, 11, 9);
            ForeColor = Color.FromArgb(232, 243, 236);
            Icon icon = MainForm.LoadAppIcon();
            if (icon != null) Icon = icon;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;

            Label heading = new Label
            {
                Text = "CODEPULSE " + info.Latest + " is available",
                Font = new Font("Segoe UI", 14f, FontStyle.Bold),
                ForeColor = Color.FromArgb(74, 222, 128),
                AutoSize = true,
                Location = new Point(22, 18)
            };
            Controls.Add(heading);

            Label meta = new Label
            {
                Text = "You have version " + currentVersion + "." + (info.ReleaseDate.Length > 0 ? " Released " + info.ReleaseDate + "." : "")
                    + (mandatoryUpdate ? " This update is required." : ""),
                ForeColor = Color.FromArgb(138, 160, 148),
                AutoSize = false,
                Bounds = new Rectangle(24, 52, 500, 40)
            };
            Controls.Add(meta);

            Label notesTitle = new Label
            {
                Text = "Release notes",
                ForeColor = Color.FromArgb(232, 243, 236),
                Font = new Font("Segoe UI", 9f, FontStyle.Bold),
                AutoSize = true,
                Location = new Point(24, 96)
            };
            Controls.Add(notesTitle);

            TextBox notes = new TextBox
            {
                Multiline = true,
                ReadOnly = true,
                ScrollBars = ScrollBars.Vertical,
                BackColor = Color.FromArgb(15, 23, 19),
                ForeColor = Color.FromArgb(232, 243, 236),
                BorderStyle = BorderStyle.FixedSingle,
                Bounds = new Rectangle(24, 120, 500, 150),
                Text = string.IsNullOrWhiteSpace(info.Notes) ? "No release notes were given." : info.Notes
            };
            Controls.Add(notes);

            Label details = new Label
            {
                Text = "Size: " + Math.Round(info.Size / 1048576.0, 1) + " MB. The app checks the file SHA-256 before it runs the installer.",
                ForeColor = Color.FromArgb(138, 160, 148),
                AutoSize = false,
                Bounds = new Rectangle(24, 280, 500, 32)
            };
            Controls.Add(details);

            Button download = new Button
            {
                Text = "Download and install",
                BackColor = Color.FromArgb(0, 200, 120),
                ForeColor = Color.FromArgb(4, 18, 10),
                FlatStyle = FlatStyle.Flat,
                Bounds = new Rectangle(360, 348, 164, 34),
                DialogResult = DialogResult.None
            };
            download.FlatAppearance.BorderSize = 0;
            download.Click += delegate { StartDownload = true; Close(); };
            Controls.Add(download);

            Button later = new Button
            {
                Text = mandatoryUpdate ? "Exit CODEPULSE" : "Later",
                BackColor = Color.FromArgb(18, 40, 27),
                ForeColor = Color.FromArgb(232, 243, 236),
                FlatStyle = FlatStyle.Flat,
                Bounds = new Rectangle(252, 348, 96, 34)
            };
            later.FlatAppearance.BorderColor = Color.FromArgb(45, 90, 64);
            later.Click += delegate { Close(); };
            Controls.Add(later);
        }

        protected override void OnFormClosed(FormClosedEventArgs e)
        {
            base.OnFormClosed(e);
            if (mandatory && !StartDownload)
            {
                try { Application.Exit(); } catch { }
            }
        }
    }

    public class ProgressForm : Form
    {
        private readonly ProgressBar bar;
        private readonly Label label;
        private readonly Label detail;

        public ProgressForm(string title)
        {
            Text = title;
            Width = 420;
            Height = 170;
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            ControlBox = false;
            StartPosition = FormStartPosition.CenterParent;
            BackColor = Color.FromArgb(8, 11, 9);
            ForeColor = Color.FromArgb(232, 243, 236);
            label = new Label { Text = "Preparing download...", ForeColor = Color.FromArgb(232, 243, 236), Bounds = new Rectangle(20, 18, 360, 24) };
            bar = new ProgressBar { Bounds = new Rectangle(20, 50, 360, 20), Minimum = 0, Maximum = 100 };
            detail = new Label { Text = "", ForeColor = Color.FromArgb(138, 160, 148), Bounds = new Rectangle(20, 80, 360, 24) };
            Controls.Add(label);
            Controls.Add(bar);
            Controls.Add(detail);
        }

        public void SetProgress(int percent, long done, long total)
        {
            if (IsDisposed) return;
            bar.Value = Math.Max(0, Math.Min(100, percent));
            label.Text = "Downloading update... " + percent + "%";
            detail.Text = Math.Round(done / 1048576.0, 1) + " MB of " + Math.Round(total / 1048576.0, 1) + " MB";
        }

        public void SetMessage(string text)
        {
            if (IsDisposed) return;
            label.Text = text;
        }
    }

    public class MainForm : Form
    {
        private readonly string startUrl;
        private readonly string siteRoot;
        private readonly string startPath;
        private readonly bool startedAtLogin;
        private readonly WebView2 web = new WebView2();
        private readonly Panel offlineBar = new Panel();
        private readonly Label offlineLabel = new Label();
        private readonly Button offlineSyncButton = new Button();
        private readonly Button offlineOpenButton = new Button();
        private readonly Panel updateBar = new Panel();
        private readonly LinkLabel updateLink = new LinkLabel();
        private readonly FlowLayoutPanel navBar = new FlowLayoutPanel();
        private readonly Button navHomeButton = new Button();
        private readonly Button navBackButton = new Button();
        private readonly Button navForwardButton = new Button();
        private readonly Button navReloadButton = new Button();
        private readonly AppSettings settings;
        private readonly OfflineCache cache;
        private readonly OfflineQueue queue;
        private readonly ApiClient api;
        private readonly NotificationService notificationService;
        private readonly OfflineSyncer syncer;
        private readonly Icon appIcon;
        private NotifyIcon tray;
        private ToolStripMenuItem startupMenuItem;
        private readonly System.Windows.Forms.Timer notifyTimer = new System.Windows.Forms.Timer();
        private readonly System.Windows.Forms.Timer syncTimer = new System.Windows.Forms.Timer();
        private readonly System.Windows.Forms.Timer networkTimer = new System.Windows.Forms.Timer();
        private readonly System.Windows.Forms.Timer initialTimer = new System.Windows.Forms.Timer();
        private readonly object stateLock = new object();
        private bool coreReady;
        private bool offlineByNetwork;
        private bool offlineByFailure;
        private bool exiting;
        private bool sessionNoticeShown;
        private bool fullscreen;
        private bool helloUnlocked;
        private FormWindowState stateBeforeFullscreen = FormWindowState.Normal;
        private string lastSiteUrl;
        private string lastSyncError = "";
        private string lastUpdateCheckAt = "";
        private string updateError = "";

        private UpdateInfo updateInfo = new UpdateInfo();
        private bool downloading;
        private double downloadProgress;
        private bool downloaded;
        private bool verified;
        private List<string> conflicts = new List<string>();
        private ProgressForm progressForm;
        private string balloonRoute = "";
        private Action balloonAction;
        private DateTime lastCrash = DateTime.MinValue;
        private int crashCount;


        public static Icon LoadAppIcon()
        {
            try
            {
                Assembly assembly = Assembly.GetExecutingAssembly();
                using (Stream stream = assembly.GetManifestResourceStream("icon.ico"))
                {
                    if (stream != null) return new Icon(stream);
                }
            }
            catch
            {
            }
            try { return Icon.ExtractAssociatedIcon(Application.ExecutablePath); } catch { return SystemIcons.Application; }
        }

        public MainForm(string url, string deepPath, bool startup)
        {
            startUrl = url;
            startPath = deepPath ?? "";
            startedAtLogin = startup;
            siteRoot = SiteUtil.RootUrl(startUrl);
            AppPaths.Init();
            settings = AppSettings.Load();
            cache = OfflineCache.Load();
            queue = OfflineQueue.Load();
            string apiEnv = Environment.GetEnvironmentVariable("CODEPULSE_API_URL");
            api = new ApiClient(string.IsNullOrWhiteSpace(apiEnv) ? Program.DefaultApiBase : apiEnv);
            api.TokensChanged += OnTokensChanged;
            notificationService = new NotificationService(settings, api, OnNativeNotification);
            syncer = new OfflineSyncer(api, cache, queue);
            appIcon = LoadAppIcon();

            Text = "CODEPULSE";
            Width = settings.WindowWidth;
            Height = settings.WindowHeight;
            MinimumSize = new Size(360, 480);
            BackColor = Color.FromArgb(8, 11, 9);
            if (appIcon != null) Icon = appIcon;
            StartPosition = FormStartPosition.Manual;
            bool placeOnScreen = settings.WindowX != 0 || settings.WindowY != 0;
            Rectangle saved = new Rectangle(settings.WindowX, settings.WindowY, settings.WindowWidth, settings.WindowHeight);
            if (placeOnScreen && Screen.AllScreens.Any(screen => screen.WorkingArea.IntersectsWith(saved)))
            {
                Location = new Point(settings.WindowX, settings.WindowY);
            }
            else
            {
                StartPosition = FormStartPosition.CenterScreen;
            }
            if (settings.WindowMaximized) WindowState = FormWindowState.Maximized;

            web.DefaultBackgroundColor = Color.FromArgb(8, 11, 9);
            web.Dock = DockStyle.Fill;

            navBar.Dock = DockStyle.Fill;
            navBar.Height = 42;
            navBar.MinimumSize = new Size(0, 42);
            navBar.AutoSize = false;
            navBar.FlowDirection = FlowDirection.LeftToRight;
            navBar.WrapContents = false;
            navBar.BackColor = Color.FromArgb(16, 32, 25);
            navBar.Padding = new Padding(10, 6, 10, 6);
            navBar.Margin = new Padding(0);
            Label navBrand = new Label();
            navBrand.Text = "CODEPULSE";
            navBrand.ForeColor = Color.FromArgb(74, 222, 128);
            navBrand.Font = new Font("Segoe UI", 10f, FontStyle.Bold);
            navBrand.AutoSize = true;
            navBrand.Margin = new Padding(0, 6, 16, 0);
            navBar.Controls.Add(navBrand);
            ConfigureNavButton(navHomeButton, L("Home", "خانه"), 78);
            navHomeButton.Click += delegate { NavigateTo(siteRoot + "/"); };
            navBar.Controls.Add(navHomeButton);
            ConfigureNavButton(navBackButton, L("Back", "عقب"), 78);
            navBackButton.Click += delegate
            {
                if (coreReady && web.CoreWebView2.CanGoBack) web.CoreWebView2.GoBack();
            };
            navBar.Controls.Add(navBackButton);
            ConfigureNavButton(navForwardButton, L("Forward", "جلو"), 86);
            navForwardButton.Click += delegate
            {
                if (coreReady && web.CoreWebView2.CanGoForward) web.CoreWebView2.GoForward();
            };
            navBar.Controls.Add(navForwardButton);
            ConfigureNavButton(navReloadButton, L("Reload", "بارگذاری"), 86);
            navReloadButton.Click += delegate
            {
                if (coreReady) web.CoreWebView2.Reload();
            };
            navBar.Controls.Add(navReloadButton);

            offlineBar.Dock = DockStyle.Fill;
            offlineBar.Height = 38;
            offlineBar.Margin = new Padding(0);
            offlineBar.BackColor = Color.FromArgb(40, 32, 12);
            offlineBar.Visible = false;
            offlineLabel.Dock = DockStyle.Fill;
            offlineLabel.TextAlign = ContentAlignment.MiddleLeft;
            offlineLabel.ForeColor = Color.FromArgb(232, 200, 120);
            offlineLabel.Padding = new Padding(12, 0, 0, 0);
            offlineLabel.Text = "";
            ConfigureBarButton(offlineOpenButton, "Open online", 96);
            offlineOpenButton.Click += delegate
            {
                offlineByNetwork = false;
                NavigateTo(siteRoot + "/", true);
            };
            ConfigureBarButton(offlineSyncButton, "Sync now", 84);
            offlineSyncButton.Click += delegate { StartSync(); };
            offlineBar.Controls.Add(offlineLabel);
            offlineBar.Controls.Add(offlineOpenButton);
            offlineBar.Controls.Add(offlineSyncButton);

            updateBar.BackColor = Color.FromArgb(18, 40, 27);
            updateBar.Height = 36;
            updateBar.Margin = new Padding(0);
            updateBar.Visible = false;
            updateBar.Dock = DockStyle.Fill;
            updateLink.Dock = DockStyle.Fill;
            updateLink.Margin = new Padding(0);
            updateLink.TextAlign = ContentAlignment.MiddleCenter;
            updateLink.LinkColor = Color.FromArgb(74, 222, 128);
            updateLink.ActiveLinkColor = Color.White;
            updateLink.VisitedLinkColor = Color.FromArgb(74, 222, 128);
            updateLink.LinkClicked += delegate { ShowUpdateDialog(); };
            updateBar.Controls.Add(updateLink);

            TableLayoutPanel layout = new TableLayoutPanel();
            layout.Dock = DockStyle.Fill;
            layout.ColumnCount = 1;
            layout.RowCount = 4;
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100f));
            layout.Controls.Add(navBar, 0, 0);
            layout.Controls.Add(offlineBar, 0, 1);
            layout.Controls.Add(updateBar, 0, 2);
            layout.Controls.Add(web, 0, 3);
            Controls.Add(layout);

            CreateTray();

            Load += OnLoad;
            FormClosing += OnFormClosing;
            Resize += OnResize;

            notifyTimer.Interval = 15000;
            notifyTimer.Tick += delegate { RunPolling(); };
            syncTimer.Interval = 300000;
            syncTimer.Tick += delegate
            {
                if (settings.OfflineSync && api.HasSession && HasNetwork()) StartSync();
            };
            networkTimer.Interval = 4000;
            networkTimer.Tick += delegate { CheckConnectivity(); };
            initialTimer.Interval = 6000;
            initialTimer.Tick += delegate
            {
                initialTimer.Stop();
                if (settings.AutoUpdateChecks) StartUpdateCheck(false);
                StartSync();
            };
        }

        private static void ConfigureNavButton(Button button, string text, int width)
        {
            button.Text = text;
            button.Width = width;
            button.Height = 28;
            button.FlatStyle = FlatStyle.Flat;
            button.BackColor = Color.FromArgb(27, 58, 41);
            button.ForeColor = Color.FromArgb(74, 222, 128);
            button.Font = new Font("Segoe UI", 9f, FontStyle.Bold);
            button.FlatAppearance.BorderColor = Color.FromArgb(45, 90, 64);
            button.Margin = new Padding(0, 0, 6, 0);
        }

        private void UpdateNavButtons()
        {
            if (!coreReady)
            {
                navBackButton.Enabled = false;
                navForwardButton.Enabled = false;
                return;
            }
            try
            {
                navBackButton.Enabled = web.CoreWebView2.CanGoBack;
                navForwardButton.Enabled = web.CoreWebView2.CanGoForward;
            }
            catch
            {
            }
        }

        private static void ConfigureBarButton(Button button, string text, int width)
        {
            button.Text = text;
            button.Width = width;
            button.Dock = DockStyle.Right;
            button.FlatStyle = FlatStyle.Flat;
            button.BackColor = Color.FromArgb(27, 58, 41);
            button.ForeColor = Color.FromArgb(74, 222, 128);
            button.FlatAppearance.BorderColor = Color.FromArgb(45, 90, 64);
            button.Margin = new Padding(4, 5, 4, 5);
        }

        private string L(string en, string fa)
        {
            return settings.LastLanguage == "fa" ? fa : en;
        }

        private void CreateTray()
        {
            tray = new NotifyIcon();
            tray.Icon = appIcon ?? SystemIcons.Application;
            tray.Text = "CODEPULSE";
            tray.Visible = true;
            ContextMenuStrip menu = new ContextMenuStrip();
            menu.Items.Add(L("Open CODEPULSE", "باز کردن کدپالس"), null, delegate { ShowApp(); });
            menu.Items.Add(L("Open Dashboard", "باز کردن داشبورد"), null, delegate { OpenRoute("/dashboard"); });
            menu.Items.Add(L("Open Daily Practice", "باز کردن تمرین روزانه"), null, delegate { OpenRoute("/daily"); });
            menu.Items.Add(L("Open Upcoming Contests", "باز کردن مسابقات پیش‌رو"), null, delegate { OpenRoute("/contests"); });
            menu.Items.Add(L("Open Notifications", "باز کردن اعلان‌ها"), null, delegate { OpenRoute("/settings?tab=notifications"); });
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(L("Check for Updates", "بررسی به‌روزرسانی"), null, delegate { StartUpdateCheck(true); });
            menu.Items.Add(L("Application Settings", "تنظیمات برنامه"), null, delegate { OpenRoute("/settings?tab=application"); });
            startupMenuItem = new ToolStripMenuItem(L("Start with the computer", "شروع با روشن شدن رایانه"));
            startupMenuItem.Checked = settings.StartupOnLogin;
            startupMenuItem.Click += delegate
            {
                settings.UpdateFromBridge("startupOnLogin", !settings.StartupOnLogin);
                Program.ApplyStartup(settings.StartupOnLogin);
                startupMenuItem.Checked = settings.StartupOnLogin;
            };
            menu.Items.Add(startupMenuItem);
            menu.Items.Add(new ToolStripSeparator());
            menu.Items.Add(L("Exit", "خروج"), null, delegate { ExitApp(); });
            tray.ContextMenuStrip = menu;
            tray.DoubleClick += delegate { ShowApp(); };
            tray.BalloonTipClicked += delegate
            {
                Action action = balloonAction;
                string route = balloonRoute;
                balloonAction = null;
                balloonRoute = "";
                if (action != null) action();
                else if (!string.IsNullOrEmpty(route))
                {
                    ShowApp();
                    NavigateTo(route);
                }
            };
        }

        private void OnLoad(object sender, EventArgs e)
        {
            if (settings.AppLock && !startedAtLogin && !helloUnlocked)
            {
                Hide();
                if (!WindowsHello.Verify(L("Unlock CODEPULSE", "باز کردن قفل کدپالس")))
                {
                    BeginInvoke((Action)Close);
                    return;
                }
                helloUnlocked = true;
                Show();
            }
            // Hook the named event that lets a second app start (or a codepulse:// link) show this window.
            Thread listener = new Thread(delegate()
            {
                while (true)
                {
                    try
                    {
                        Program.ShowEventSignal.WaitOne();
                        if (IsDisposed) return;
                        string pending = "";
                        try
                        {
                            string pendingFile = Path.Combine(AppPaths.Local, "pending-nav.txt");
                            if (File.Exists(pendingFile))
                            {
                                pending = File.ReadAllText(pendingFile).Trim();
                                File.Delete(pendingFile);
                            }
                        }
                        catch { }
                        OnUi(delegate
                        {
                            ShowApp();
                            if (!string.IsNullOrEmpty(pending)) NavigateTo(pending);
                        });
                    }
                    catch
                    {
                        return;
                    }
                }
            });
            listener.IsBackground = true;
            listener.Start();
            if (startedAtLogin) BeginInvoke((Action)delegate { if (settings.MinimizeToTray) HideToTray(); });
            // Start WebView2 after the handle exists.
            BeginInvoke((Action)(async () => await InitializeWebView()));
        }

        private async System.Threading.Tasks.Task InitializeWebView()
        {
            try
            {
                string debugPort = Environment.GetEnvironmentVariable("CODEPULSE_DEBUG_PORT");
                CoreWebView2EnvironmentOptions options = null;
                if (!string.IsNullOrEmpty(debugPort))
                {
                    options = new CoreWebView2EnvironmentOptions("--remote-debugging-port=" + debugPort);
                }
                CoreWebView2Environment environment = await CoreWebView2Environment.CreateAsync(null, null, options);
                await web.EnsureCoreWebView2Async(environment);
                CoreWebView2 core = web.CoreWebView2;
                coreReady = true;
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = true;
                core.Settings.AreDevToolsEnabled = Environment.GetEnvironmentVariable("CODEPULSE_DEVTOOLS") == "1";
                core.Settings.IsZoomControlEnabled = true;
                core.DocumentTitleChanged += delegate
                {
                    Text = string.IsNullOrEmpty(core.DocumentTitle) ? "CODEPULSE" : core.DocumentTitle;
                };
                core.NewWindowRequested += delegate(object s, CoreWebView2NewWindowRequestedEventArgs args)
                {
                    args.Handled = true;
                    if (IsInternal(args.Uri)) NavigateTo(args.Uri);
                    else OpenExternal(args.Uri);
                };
                core.NavigationStarting += delegate(object s, CoreWebView2NavigationStartingEventArgs args)
                {
                    if (!IsInternal(args.Uri))
                    {
                        args.Cancel = true;
                        OpenExternal(args.Uri);
                    }
                };
                core.DownloadStarting += OnDownloadStarting;
                core.ProcessFailed += OnProcessFailed;
                core.WebMessageReceived += OnWebMessage;
                core.NavigationCompleted += OnNavigationCompleted;
                core.SourceChanged += delegate { UpdateNavButtons(); };
                core.PermissionRequested += delegate(object s, CoreWebView2PermissionRequestedEventArgs args)
                {
                    if (args.PermissionKind == CoreWebView2PermissionKind.ClipboardRead)
                    {
                        args.State = CoreWebView2PermissionState.Allow;
                    }
                };
                await core.AddScriptToExecuteOnDocumentCreatedAsync(BridgeScript());
                string cacheScript = OfflineWeb.BuildSyncScript(cache);
                if (!string.IsNullOrEmpty(cacheScript)) await core.AddScriptToExecuteOnDocumentCreatedAsync(cacheScript);
                string initial = startUrl;
                if (!string.IsNullOrEmpty(startPath))
                {
                    initial = startPath.StartsWith("http", StringComparison.OrdinalIgnoreCase)
                        ? startPath
                        : siteRoot + (startPath.StartsWith("/") ? startPath : "/" + startPath);
                }
                lastSiteUrl = initial;
                web.Source = new Uri(initial);
                networkTimer.Start();
                notifyTimer.Start();
                syncTimer.Start();
                initialTimer.Start();
                onlineCheckStart();
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "CODEPULSE could not start.\n\n" + ex.Message + "\n\nInstall the Microsoft Edge WebView2 Runtime and try again.",
                    "CODEPULSE", MessageBoxButtons.OK, MessageBoxIcon.Error);
                ExitApp();
            }
        }

        private void onlineCheckStart()
        {
            offlineByNetwork = !HasNetwork();
            UpdateOfflineBar();
        }

        private string BridgeScript()
        {
            string shim = "(function(){\n"
                + "if (window.CodePulseNative) return;\n"
                + "var seq = 0; var pending = {};\n"
                + "window.__codepulseNativeResolve = function(id, payload){\n"
                + "  var res; try { res = typeof payload === 'string' ? JSON.parse(payload) : payload; } catch (e) { res = { ok:false, error:'Invalid native response' }; }\n"
                + "  var done = pending[id]; if (done) { delete pending[id]; done(res); }\n"
                + "};\n"
                + "window.CodePulseNative = { platform:'windows', version:'" + Program.AppVersion + "', invoke:function(method, args){\n"
                + "  return new Promise(function(resolve){\n"
                + "    var id = 'cp' + (++seq);\n"
                + "    pending[id] = resolve;\n"
                + "    window.chrome.webview.postMessage({ id:id, method:method, args:args || {} });\n"
                + "  });\n"
                + "}};\n"
                + "function onKey(event){\n"
                + "  var key = event.key; var ctrl = event.ctrlKey || event.metaKey;\n"
                + "  var name = null;\n"
                + "  if (event.key === 'F5' || (ctrl && !event.shiftKey && key.toLowerCase() === 'r')) name = 'reload';\n"
                + "  else if (event.key === 'F11') name = 'fullscreen';\n"
                + "  else if (ctrl && (key === '+' || key === '=')) name = 'zoom-in';\n"
                + "  else if (ctrl && key === '-') name = 'zoom-out';\n"
                + "  else if (ctrl && key === '0') name = 'zoom-reset';\n"
                + "  else if (event.altKey && key === 'ArrowLeft') name = 'back';\n"
                + "  else if (event.altKey && key === 'ArrowRight') name = 'forward';\n"
                + "  else if (ctrl && event.shiftKey && key.toLowerCase() === 'c') name = 'copy-link';\n"
                + "  if (name) { event.preventDefault(); window.CodePulseNative.invoke('shortcut', { name:name }); }\n"
                + "}\n"
                + "window.addEventListener('keydown', onKey, true);\n"
                + "})();";
            return shim;
        }

        private void OnNavigationCompleted(object sender, CoreWebView2NavigationCompletedEventArgs e)
        {
            UpdateNavButtons();
            if (e.IsSuccess)
            {
                offlineByFailure = false;
                try { lastSiteUrl = web.CoreWebView2.Source; } catch { }
                PushOfflineCacheToPage();
                UpdateOfflineBar();
                RefreshSessionAndPoll();
            }
            else
            {
                offlineByFailure = true;
                UpdateOfflineBar();
            }
        }

        private bool HasNetwork()
        {
            try { return NetworkInterface.GetIsNetworkAvailable(); } catch { return true; }
        }

        private bool IsOnline
        {
            get { return HasNetwork() && !offlineByFailure; }
        }

        private bool IsInternal(string uri)
        {
            try
            {
                Uri candidate = new Uri(uri);
                Uri start = new Uri(startUrl);
                return candidate.Scheme == start.Scheme && string.Equals(candidate.Host, start.Host, StringComparison.OrdinalIgnoreCase);
            }
            catch
            {
                return false;
            }
        }

        private void OpenExternal(string uri)
        {
            try
            {
                Uri target = new Uri(uri);
                if (target.Scheme == "http" || target.Scheme == "https" || target.Scheme == "mailto")
                {
                    Process.Start(new ProcessStartInfo(uri) { UseShellExecute = true });
                }
            }
            catch
            {
            }
        }

        private void OnDownloadStarting(object sender, CoreWebView2DownloadStartingEventArgs e)
        {
            try
            {
                string suggested = Path.GetFileName(e.ResultFilePath ?? "");
                if (string.IsNullOrEmpty(suggested))
                {
                    try { suggested = Path.GetFileName(new Uri(e.DownloadOperation.Uri).AbsolutePath); } catch { suggested = "codepulse-download"; }
                }
                if (string.IsNullOrEmpty(suggested)) suggested = "codepulse-download";
                e.Handled = true;
                SaveFileDialog dialog = new SaveFileDialog();
                dialog.FileName = suggested;
                try { dialog.InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.UserProfile) + "\\Downloads"; } catch { }
                if (dialog.ShowDialog(this) != DialogResult.OK)
                {
                    e.Cancel = true;
                    return;
                }
                string targetPath = dialog.FileName;
                e.ResultFilePath = targetPath;
                CoreWebView2DownloadOperation operation = e.DownloadOperation;
                operation.StateChanged += delegate
                {
                    try
                    {
                        if (operation.State == CoreWebView2DownloadState.Completed)
                        {
                            OnUi(delegate
                            {
                                ShowBalloon(L("Download complete", "دانلود تمام شد"), Path.GetFileName(targetPath), "", delegate { OpenPath(targetPath); });
                            });
                        }
                        else if (operation.State == CoreWebView2DownloadState.Interrupted)
                        {
                            OnUi(delegate { ShowBalloon(L("Download stopped", "دانلود متوقف شد"), Path.GetFileName(targetPath), "", null); });
                        }
                    }
                    catch { }
                };
            }
            catch (Exception ex)
            {
                OnUi(delegate { ShowBalloon(L("Download failed", "دانلود ناموفق بود"), ex.Message, "", null); });
            }
        }

        private void OpenPath(string path)
        {
            try
            {
                if (File.Exists(path)) Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
            }
            catch
            {
            }
        }

        private void OnProcessFailed(object sender, CoreWebView2ProcessFailedEventArgs e)
        {
            OnUi(delegate
            {
                DateTime now = DateTime.UtcNow;
                if ((now - lastCrash).TotalMinutes > 1) crashCount = 0;
                lastCrash = now;
                crashCount++;
                if (crashCount > 3)
                {
                    MessageBox.Show(this,
                        "CODEPULSE has a display problem that keeps coming back.\n\nClose CODEPULSE and open it again. If it still fails, reinstall CODEPULSE from the website.",
                        "CODEPULSE", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    return;
                }
                try
                {
                    if (coreReady)
                    {
                        web.CoreWebView2.Reload();
                    }
                }
                catch
                {
                }
            });
        }

        private void OnTokensChanged(string access, string refresh)
        {
            OnUi(delegate
            {
                if (!coreReady) return;
                try
                {
                    string json = Json.Serialize(new Dictionary<string, object> { { "access", access ?? "" }, { "refresh", refresh ?? "" } });
                    string script = access == null || access.Length == 0
                        ? "try{localStorage.removeItem('codepulse_tokens');}catch(e){}"
                        : "try{localStorage.setItem('codepulse_tokens'," + Json.JsLiteral(json) + ");}catch(e){}";
                    coreExecute(script);
                }
                catch { }
            });
        }

        private async void coreExecute(string script)
        {
            try
            {
                if (coreReady) await web.CoreWebView2.ExecuteScriptAsync(script);
            }
            catch
            {
            }
        }

        private void PushOfflineCacheToPage()
        {
            if (!coreReady) return;
            string script = OfflineWeb.BuildSyncScript(cache);
            if (!string.IsNullOrEmpty(script)) coreExecute(script);
        }

        private void OnNativeNotification(NativeNotification notification)
        {
            OnUi(delegate
            {
                string route = notification.Route;
                ShowBalloon(notification.Title, notification.Message, route, null);
            });
        }

        private void ShowBalloon(string title, string message, string route, Action action)
        {
            if (string.IsNullOrEmpty(message)) message = " ";
            balloonRoute = route ?? "";
            balloonAction = action;
            try { tray.ShowBalloonTip(6000, title, message, ToolTipIcon.Info); } catch { }
        }

        private void UpdateOfflineBar()
        {
            if (!offlineByFailure)
            {
                offlineBar.Visible = false;
                return;
            }
            string stamp;
            lock (cache.Sync) stamp = cache.LastSync;
            string when = L("never", "هرگز");
            if (!string.IsNullOrEmpty(stamp))
            {
                DateTimeOffset parsed;
                if (DateTimeOffset.TryParse(stamp, System.Globalization.CultureInfo.InvariantCulture,
                    System.Globalization.DateTimeStyles.AssumeUniversal, out parsed))
                {
                    when = parsed.ToLocalTime().ToString("yyyy-MM-dd HH:mm", System.Globalization.CultureInfo.InvariantCulture);
                }
            }
            string prefix = offlineByNetwork ? L("You are offline.", "آفلاین هستید.") : L("Cannot reach CODEPULSE.", "به کدپالس نمی‌رسیم.");
            offlineLabel.Text = prefix + " " + L("Last sync", "آخرین همگام‌سازی") + ": " + when;
            offlineSyncButton.Enabled = HasNetwork();
            offlineBar.Visible = true;
        }

        private void CheckConnectivity()
        {
            bool network = HasNetwork();
            if (network == !offlineByNetwork) return;
            offlineByNetwork = !network;
            if (network)
            {
                offlineByFailure = false;
                UpdateOfflineBar();
                string target = string.IsNullOrEmpty(lastSiteUrl) ? siteRoot + "/" : lastSiteUrl;
                try { if (coreReady) web.CoreWebView2.Navigate(target); } catch { }
                StartSync();
            }
            else
            {
                offlineByFailure = false;
                UpdateOfflineBar();
            }
        }

        private void NavigateTo(string routeOrUrl, bool force = false)
        {
            if (!coreReady) return;
            string target = routeOrUrl;
            if (!target.StartsWith("http", StringComparison.OrdinalIgnoreCase))
            {
                target = siteRoot + (target.StartsWith("/") ? target : "/" + target);
            }
            offlineByFailure = false;
            try { web.CoreWebView2.Navigate(target); } catch { }
        }

        private void OpenRoute(string route)
        {
            ShowApp();
            NavigateTo(route);
        }

        private void ShowApp()
        {
            if (InvokeRequired) { BeginInvoke((Action)ShowApp); return; }
            if (settings.AppLock && !helloUnlocked)
            {
                if (!WindowsHello.Verify(L("Unlock CODEPULSE", "باز کردن قفل کدپالس"))) return;
                helloUnlocked = true;
            }
            Show();
            if (WindowState == FormWindowState.Minimized) WindowState = FormWindowState.Normal;
            ShowInTaskbar = true;
            Activate();
            BringToFront();
        }

        private void HideToTray()
        {
            if (tray == null) return;
            if (settings.AppLock) helloUnlocked = false;
            Hide();
            ShowInTaskbar = false;
            if (!settings.TrayHintShown)
            {
                settings.TrayHintShown = true;
                settings.Save();
                ShowBalloon("CODEPULSE", L("CODEPULSE is still running in the tray.", "کدپالس در سینی سیستم در حال اجرا است."), "", delegate { ShowApp(); });
            }
        }

        private void OnResize(object sender, EventArgs e)
        {
            if (WindowState == FormWindowState.Minimized && (settings.MinimizeToTray || settings.BackgroundNotifications) && tray != null)
            {
                HideToTray();
            }
        }

        private void OnFormClosing(object sender, FormClosingEventArgs e)
        {
            if (!exiting && e.CloseReason == CloseReason.UserClosing && (settings.CloseToTray || settings.BackgroundNotifications) && tray != null)
            {
                e.Cancel = true;
                HideToTray();
                return;
            }
            if (!exiting && settings.WindowMaximized == false && WindowState == FormWindowState.Normal)
            {
                lock (settings.Sync)
                {
                    settings.WindowX = Left;
                    settings.WindowY = Top;
                    settings.WindowWidth = Width;
                    settings.WindowHeight = Height;
                    settings.WindowMaximized = false;
                    settings.Save();
                }
            }
            else if (!exiting)
            {
                lock (settings.Sync)
                {
                    settings.WindowMaximized = WindowState == FormWindowState.Maximized;
                    settings.Save();
                }
            }
            Cleanup();
        }

        private void ExitApp()
        {
            exiting = true;
            Close();
            Application.Exit();
        }

        private void Cleanup()
        {
            try { notifyTimer.Stop(); syncTimer.Stop(); networkTimer.Stop(); initialTimer.Stop(); } catch { }
            try { if (tray != null) { tray.Visible = false; tray.Dispose(); tray = null; } } catch { }
        }

        private void OnUi(Action action)
        {
            try
            {
                if (IsDisposed || !IsHandleCreated) return;
                if (InvokeRequired) BeginInvoke(action);
                else action();
            }
            catch
            {
            }
        }

        private async void RefreshSessionAndPoll()
        {
            await RefreshSessionFromPage();
            if (api.HasSession) RunPolling();
        }

        private async System.Threading.Tasks.Task RefreshSessionFromPage()
        {
            if (!coreReady || !IsOnline) return;
            try
            {
                string script = "(function(){try{return JSON.stringify({tokens: localStorage.getItem('codepulse_tokens')||'', lang: localStorage.getItem('codepulse_language')||''});}catch(e){return '{}';}})()";
                string result = await web.CoreWebView2.ExecuteScriptAsync(script);
                string inner = Json.Parse(result) as string;
                if (string.IsNullOrEmpty(inner)) return;
                Dictionary<string, object> data = Json.ToDict(inner);
                if (data == null) return;
                string lang = Json.Str(data, "lang");
                if (lang == "fa" || lang == "en")
                {
                    if (settings.LastLanguage != lang)
                    {
                        settings.LastLanguage = lang;
                        settings.Save();
                    }
                }
                string tokensRaw = Json.Str(data, "tokens");
                Dictionary<string, object> tokens = tokensRaw.Length > 0 ? Json.ToDict(tokensRaw) : null;
                string access = tokens != null ? Json.Str(tokens, "access") : "";
                string refresh = tokens != null ? Json.Str(tokens, "refresh") : "";
                if (access.Length > 0)
                {
                    sessionNoticeShown = false;
                    api.SetTokens(access, refresh);
                }
                else if (IsInternal(web.CoreWebView2.Source ?? ""))
                {
                    api.ClearSession();
                }
            }
            catch
            {
            }
        }

        private void RunPolling()
        {
            if (!coreReady || !IsOnline) return;
            if (!api.HasSession) return;
            ThreadPool.QueueUserWorkItem(delegate
            {
                string error = notificationService.Poll();
                OnUi(delegate
                {
                    if (api.SessionExpired && !sessionNoticeShown)
                    {
                        sessionNoticeShown = true;
                        ShowBalloon(L("Session expired", "نشست منقضی شد"), L("Sign in to CODEPULSE again to get notifications.", "برای دریافت اعلان‌ها دوباره وارد کدپالس شو."), "/login", null);
                    }
                    if (!string.IsNullOrEmpty(error) && error.StartsWith("Session expired"))
                    {
                        if (!sessionNoticeShown)
                        {
                            sessionNoticeShown = true;
                            ShowBalloon(L("Session expired", "نشست منقضی شد"), L("Sign in to CODEPULSE again to get notifications.", "برای دریافت اعلان‌ها دوباره وارد کدپالس شو."), "/login", null);
                        }
                    }
                });
            });
        }

        private void StartSync()
        {
            if (!coreReady) return;
            if (!HasNetwork())
            {
                lock (stateLock) lastSyncError = L("No internet connection.", "اینترنت در دسترس نیست.");
                UpdateOfflineBar();
                return;
            }
            if (!api.HasSession) return;
            ThreadPool.QueueUserWorkItem(delegate
            {
                SyncResult result = syncer.Sync();
                OnUi(delegate
                {
                    lock (stateLock)
                    {
                        conflicts = new List<string>(result.Conflicts);
                        if (result.Success) lastSyncError = "";
                        else lastSyncError = result.Error;
                    }
                    if (result.Conflicts.Count > 0)
                    {
                        ShowBalloon(L("Sync conflict", "تعارض همگام‌سازی"),
                            string.Join(", ", result.Conflicts.ToArray()) + " - " + L("The newer server data was kept.", "دادهٔ جدیدتر سرور نگه داشته شد."),
                            "", null);
                    }
                    if (!result.Success && result.SessionExpired && !sessionNoticeShown)
                    {
                        sessionNoticeShown = true;
                        ShowBalloon(L("Session expired", "نشست منقضی شد"), L("Sign in to CODEPULSE again to sync offline changes.", "برای همگام‌سازی تغییرات آفلاین دوباره وارد کدپالس شو."), "/login", null);
                    }
                    UpdateOfflineBar();
                    if (result.Success) PushOfflineCacheToPage();
                });
            });
        }

        private void StartUpdateCheck(bool manual)
        {
            if (manual && !HasNetwork())
            {
                OnUi(delegate { ShowBalloon(L("Update check failed", "بررسی به‌روزرسانی ناموفق بود"), L("No internet connection.", "اینترنت در دسترس نیست."), "", null); });
                return;
            }
            ThreadPool.QueueUserWorkItem(delegate
            {
                UpdateInfo info = null;
                string error = "";
                try
                {
                    info = UpdateService.Check(siteRoot, Program.AppVersion);
                }
                catch (Exception ex)
                {
                    error = ex.Message;
                }
                OnUi(delegate
                {
                    lock (stateLock)
                    {
                        lastUpdateCheckAt = DateTime.UtcNow.ToString("o");
                        if (info != null)
                        {
                            updateInfo = info;
                            updateError = "";
                        }
                        else
                        {
                            updateInfo = new UpdateInfo { Checked = true };
                            updateError = error;
                        }
                    }
                    if (info != null && info.Available)
                    {
                        updateBar.Visible = true;
                        updateLink.Text = info.Mandatory
                            ? L("Required update " + info.Latest + " is available - click here to install", "به‌روزرسانی الزامی " + info.Latest + " موجود است - برای نصب کلیک کن")
                            : L("New CODEPULSE version " + info.Latest + " is available - click here for details", "نسخهٔ جدید کدپالس " + info.Latest + " موجود است - برای جزئیات کلیک کن");
                        if (info.Mandatory) ShowUpdateDialog();
                        else if (!manual && (WindowState == FormWindowState.Minimized || !Visible))
                        {
                            ShowBalloon(L("Update available", "به‌روزرسانی موجود است"), "CODEPULSE " + info.Latest, "", ShowUpdateDialog);
                        }
                    }
                    else if (manual)
                    {
                        ShowBalloon(L("CODEPULSE is up to date", "کدپالس به‌روز است"),
                            info != null ? L("You have version " + Program.AppVersion + ".", "نسخهٔ شما " + Program.AppVersion + " است.") : error,
                            "", null);
                    }
                });
            });
        }

        private void ShowUpdateDialog()
        {
            UpdateInfo info;
            lock (stateLock) info = updateInfo;
            if (info == null || !info.Available) return;
            using (UpdateDialog dialog = new UpdateDialog(info, Program.AppVersion, info.Mandatory))
            {
                dialog.ShowDialog(this);
                if (dialog.StartDownload) StartUpdateDownload();
            }
        }

        private void StartUpdateDownload()
        {
            UpdateInfo info;
            lock (stateLock) info = updateInfo;
            if (info == null || !info.Available) return;
            if (downloaded && verified)
            {
                ConfirmInstall();
                return;
            }
            if (downloading) return;
            lock (stateLock)
            {
                downloading = true;
                downloadProgress = 0;
                downloaded = false;
                verified = false;
                updateError = "";
            }
            string destination = Path.Combine(AppPaths.UpdatesDir, "CODEPULSE-Setup-" + info.Latest + ".exe");
            Directory.CreateDirectory(AppPaths.UpdatesDir);
            progressForm = new ProgressForm("CODEPULSE update");
            progressForm.SetProgress(0, 0, info.Size);
            progressForm.Show(this);
            ThreadPool.QueueUserWorkItem(delegate
            {
                try
                {
                    UpdateDownloader.Download(info.DownloadUrl, destination, info.Size, info.Sha256,
                        delegate(long done, long total)
                        {
                            int percent = total > 0 ? (int)(done * 100 / total) : 0;
                            lock (stateLock) downloadProgress = percent;
                            OnUi(delegate { if (progressForm != null) progressForm.SetProgress(percent, done, total); });
                        },
                        delegate { return false; });
                    string actual = UpdateDownloader.Sha256File(destination);
                    if (!string.Equals(actual, info.Sha256, StringComparison.OrdinalIgnoreCase))
                    {
                        try { File.Delete(destination); } catch { }
                        throw new UpdateException("The downloaded file failed the SHA-256 check and was deleted.");
                    }
                    OnUi(delegate
                    {
                        if (progressForm != null) { progressForm.Close(); progressForm.Dispose(); progressForm = null; }
                        lock (stateLock)
                        {
                            downloading = false;
                            downloadProgress = 100;
                            downloaded = true;
                            verified = true;
                            updateError = "";
                        }
                        ConfirmInstall();
                    });
                }
                catch (Exception ex)
                {
                    try { if (File.Exists(destination)) File.Delete(destination); } catch { }
                    OnUi(delegate
                    {
                        if (progressForm != null) { progressForm.Close(); progressForm.Dispose(); progressForm = null; }
                        lock (stateLock)
                        {
                            downloading = false;
                            downloaded = false;
                            verified = false;
                            updateError = ex.Message;
                        }
                        MessageBox.Show(this,
                            "The update failed.\n\n" + ex.Message + "\n\nYour current CODEPULSE is unchanged. Check your internet connection and try again, or download the installer from the CODEPULSE website.",
                            "CODEPULSE update", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                    });
                }
            });
        }

        private void ConfirmInstall()
        {
            UpdateInfo info;
            lock (stateLock) info = updateInfo;
            if (info == null) return;
            string destination = Path.Combine(AppPaths.UpdatesDir, "CODEPULSE-Setup-" + info.Latest + ".exe");
            if (!File.Exists(destination)) return;
            string message = L("The update file passed the SHA-256 check.", "فایل به‌روزرسانی بررسی SHA-256 را گذراند.")
                + "\n\n" + L("CODEPULSE will now close and start the installer.", "کدپالس الان بسته می‌شود و نصب‌کننده اجرا می‌شود.")
                + "\n\n" + L("If the installer fails, open the CODEPULSE website and download the installer again, then run it. Your current version stays installed.",
                    "اگر نصب‌کننده ناموفق بود، وب‌سایت کدپالس را باز کن و نصب‌کننده را دوباره دانلود و اجرا کن. نسخهٔ فعلی تو نصب‌شده می‌ماند.");
            if (MessageBox.Show(this, message, "CODEPULSE update", MessageBoxButtons.OKCancel, MessageBoxIcon.Information) != DialogResult.OK) return;
            string installDir = Path.GetDirectoryName(Application.ExecutablePath) ?? "";
            bool installed = installDir.IndexOf("Programs\\CODEPULSE", StringComparison.OrdinalIgnoreCase) >= 0;
            bool silent = Environment.GetEnvironmentVariable("CODEPULSE_UPDATE_SILENT") == "1";
            string arguments = "/c timeout /t 2 /nobreak >nul & start \"\" \"" + destination + "\"";
            if (installed) arguments += " --dir=\"" + installDir + "\"";
            if (silent) arguments += " --silent";
            try
            {
                ProcessStartInfo launch = new ProcessStartInfo("cmd.exe", arguments);
                launch.CreateNoWindow = true;
                launch.UseShellExecute = false;
                launch.WorkingDirectory = Path.GetTempPath();
                Process.Start(launch);
                exiting = true;
                Close();
                Application.Exit();
            }
            catch (Exception ex)
            {
                MessageBox.Show(this,
                    "CODEPULSE could not start the installer.\n\n" + ex.Message + "\n\nOpen this file and run it yourself:\n" + destination,
                    "CODEPULSE update", MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
        }

        private async void OnWebMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            string id = "";
            try
            {
                Dictionary<string, object> message = Json.ToDict(e.WebMessageAsJson);
                if (message == null) return;
                id = Json.Str(message, "id");
                string method = Json.Str(message, "method");
                Dictionary<string, object> args = Json.AsDict(message.ContainsKey("args") ? message["args"] : null) ?? new Dictionary<string, object>();
                switch (method)
                {
                    case "state":
                        Respond(id, true, BuildState(), null);
                        return;
                    case "setSetting":
                    {
                        string key = Json.Str(args, "key");
                        object value = args.ContainsKey("value") ? args["value"] : null;
                        if (key == "appLock" && value is bool && (bool)value)
                        {
                            if (!WindowsHello.IsAvailable())
                            {
                                Respond(id, false, null, "Windows Hello is not set up on this PC. Set up Windows Hello in Windows Settings first.");
                                return;
                            }
                            if (!WindowsHello.Verify(L("Unlock CODEPULSE", "باز کردن قفل کدپالس")))
                            {
                                Respond(id, false, null, "Windows Hello check was cancelled.");
                                return;
                            }
                            helloUnlocked = true;
                        }
                        if (!settings.UpdateFromBridge(key, value))
                        {
                            Respond(id, false, null, "Unknown setting or invalid value.");
                            return;
                        }
                        if (key == "appLock" && value is bool && !(bool)value) helloUnlocked = true;
                        if (key == "startupOnLogin")
                        {
                            Program.ApplyStartup(settings.StartupOnLogin);
                            if (startupMenuItem != null) startupMenuItem.Checked = settings.StartupOnLogin;
                        }
                        if (key == "notifications") { sessionNoticeShown = false; }
                        Respond(id, true, BuildState(), null);
                        return;
                    }
                    case "checkUpdate":
                        StartCheckUpdateBridge(id);
                        return;
                    case "syncNow":
                        StartSyncBridge(id);
                        return;
                    case "installUpdate":
                        StartUpdateDownload();
                        Respond(id, true, BuildState(), null);
                        return;
                    case "clearCache":
                        cache.Clear();
                        coreExecute(OfflineWeb.ClearScript());
                        lock (stateLock) { conflicts = new List<string>(); lastSyncError = ""; }
                        Respond(id, true, BuildState(), null);
                        return;
                    case "requestNotificationPermission":
                        Respond(id, true, BuildState(), null);
                        return;
                    case "share":
                        try { Clipboard.SetText(siteRoot + "/"); } catch { }
                        ShowBalloon("CODEPULSE", L("Link copied to the clipboard.", "پیوند در کلیپ‌بورد کپی شد."), "", null);
                        Respond(id, true, BuildState(), null);
                        return;
                    case "queueNote":
                        queue.AddNote(Json.Int(args, "problemId", 0), "Problem #" + Json.Int(args, "problemId", 0), Json.Str(args, "notes"), Json.Str(args, "baseUpdatedAt"));
                        Respond(id, true, new Dictionary<string, object> { { "queued", true }, { "pending", queue.Count } }, null);
                        return;
                    case "queueBookmark":
                        queue.AddBookmark(Json.Int(args, "problemId", 0), "Problem #" + Json.Int(args, "problemId", 0), Json.Bool(args, "bookmarked", false), Json.Str(args, "baseUpdatedAt"));
                        Respond(id, true, new Dictionary<string, object> { { "queued", true }, { "pending", queue.Count } }, null);
                        return;
                    case "queueAction":
                    {
                        string actionType = Json.Str(args, "type");
                        Dictionary<string, object> payload = Json.AsDict(args.ContainsKey("payload") ? args["payload"] : null);
                        if (payload == null || !(actionType == "problem_notes" || actionType == "problem_bookmark" || actionType == "problem_status" || actionType == "review_complete" || actionType == "goal_progress"))
                        {
                            Respond(id, false, null, "Unknown offline action or invalid payload.");
                            return;
                        }
                        queue.AddRaw(actionType, Json.Str(args, "title"), payload);
                        Respond(id, true, new Dictionary<string, object> { { "queued", true }, { "pending", queue.Count } }, null);
                        return;
                    }
                    case "shareText":
                    {
                        string text = Json.Str(args, "text");
                        if (text.Length == 0)
                        {
                            Respond(id, false, null, "Nothing to share.");
                            return;
                        }
                        try { Clipboard.SetText(text); } catch { }
                        ShowBalloon("CODEPULSE", L("Summary copied to the clipboard.", "خلاصه در کلیپ‌بورد کپی شد."), "", null);
                        Respond(id, true, BuildState(), null);
                        return;
                    }
                    case "goOnline":
                        // Trust the user's request and let the page load decide.
                        offlineByNetwork = false;
                        offlineByFailure = false;
                        NavigateTo(siteRoot + "/", true);
                        Respond(id, true, new Dictionary<string, object> { { "navigating", true } }, null);
                        return;
                    case "shortcut":
                        HandleShortcut(Json.Str(args, "name"));
                        Respond(id, true, new Dictionary<string, object> { { "ok", true } }, null);
                        return;
                    default:
                        Respond(id, false, null, "Unknown application method.");
                        return;
                }
            }
            catch (Exception ex)
            {
                if (id.Length > 0) Respond(id, false, null, ex.Message);
            }
        }

        private void StartCheckUpdateBridge(string id)
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                UpdateInfo info = null;
                string error = "";
                try { info = UpdateService.Check(siteRoot, Program.AppVersion); }
                catch (Exception ex) { error = ex.Message; }
                OnUi(delegate
                {
                    lock (stateLock)
                    {
                        lastUpdateCheckAt = DateTime.UtcNow.ToString("o");
                        if (info != null) { updateInfo = info; updateError = ""; }
                        else { updateInfo = new UpdateInfo { Checked = true }; updateError = error; }
                    }
                    if (info != null && info.Available)
                    {
                        updateBar.Visible = true;
                        updateLink.Text = info.Mandatory
                            ? L("Required update " + info.Latest + " is available - click here to install", "به‌روزرسانی الزامی " + info.Latest + " موجود است - برای نصب کلیک کن")
                            : L("New CODEPULSE version " + info.Latest + " is available - click here for details", "نسخهٔ جدید کدپالس " + info.Latest + " موجود است - برای جزئیات کلیک کن");
                    }
                    Respond(id, true, BuildState(), null);
                });
            });
        }

        private void StartSyncBridge(string id)
        {
            if (!api.HasSession)
            {
                Respond(id, false, null, "Sign in to CODEPULSE first.");
                return;
            }
            ThreadPool.QueueUserWorkItem(delegate
            {
                SyncResult result = syncer.Sync();
                OnUi(delegate
                {
                    lock (stateLock)
                    {
                        conflicts = new List<string>(result.Conflicts);
                        lastSyncError = result.Success ? "" : result.Error;
                    }
                    UpdateOfflineBar();
                    if (result.Success) PushOfflineCacheToPage();
                    Respond(id, true, BuildState(), null);
                });
            });
        }

        private void HandleShortcut(string name)
        {
            if (!coreReady) return;
            CoreWebView2 core = web.CoreWebView2;
            try
            {
                switch (name)
                {
                    case "reload": core.Reload(); break;
                    case "fullscreen":
                        if (!fullscreen)
                        {
                            stateBeforeFullscreen = WindowState;
                            FormBorderStyle = FormBorderStyle.None;
                            WindowState = FormWindowState.Maximized;
                            fullscreen = true;
                        }
                        else
                        {
                            FormBorderStyle = FormBorderStyle.Sizable;
                            WindowState = stateBeforeFullscreen;
                            fullscreen = false;
                        }
                        break;
                    case "zoom-in": web.ZoomFactor = Math.Min(3.0, web.ZoomFactor + 0.1); break;
                    case "zoom-out": web.ZoomFactor = Math.Max(0.4, web.ZoomFactor - 0.1); break;
                    case "zoom-reset": web.ZoomFactor = 1.0; break;
                    case "back": if (core.CanGoBack) core.GoBack(); break;
                    case "forward": if (core.CanGoForward) core.GoForward(); break;
                    case "copy-link":
                        string link = core.Source;
                        if (string.IsNullOrEmpty(link)) link = siteRoot + "/";
                        try { Clipboard.SetText(link); } catch { }
                        ShowBalloon("CODEPULSE", L("Page link copied to the clipboard.", "پیوند صفحه در کلیپ‌بورد کپی شد."), "", null);
                        break;
                }
            }
            catch
            {
            }
        }

        private void Respond(string id, bool ok, object data, string error)
        {
            if (string.IsNullOrEmpty(id) || !coreReady) return;
            try
            {
                Dictionary<string, object> payload = new Dictionary<string, object>();
                payload["ok"] = ok;
                if (ok) payload["data"] = data;
                else payload["error"] = error ?? "Action failed.";
                string json = Json.Serialize(payload);
                string script = "window.__codepulseNativeResolve && window.__codepulseNativeResolve(" + Json.JsLiteral(id) + "," + Json.JsLiteral(json) + ");";
                coreExecute(script);
            }
            catch
            {
            }
        }

        private Dictionary<string, object> BuildState()
        {
            Dictionary<string, object> update = null;
            lock (stateLock)
            {
                UpdateInfo info = updateInfo;
                if (info != null && info.Checked)
                {
                    update = new Dictionary<string, object>
                    {
                        { "available", info.Available },
                        { "latest", info.Available ? info.Latest : null },
                        { "mandatory", info.Mandatory },
                        { "notes", info.Notes ?? "" },
                        { "releaseDate", info.ReleaseDate ?? "" },
                        { "downloading", downloading },
                        { "progress", downloadProgress },
                        { "downloaded", downloaded },
                        { "verified", verified },
                        { "error", updateError.Length > 0 ? updateError : null }
                    };
                }
            }
            string lastSync;
            lock (cache.Sync) lastSync = cache.LastSync;
            List<string> conflictList;
            string syncError;
            lock (stateLock)
            {
                conflictList = new List<string>(conflicts);
                syncError = lastSyncError;
            }
            Dictionary<string, object> status = new Dictionary<string, object>
            {
                { "online", IsOnline },
                { "lastSyncAt", string.IsNullOrEmpty(lastSync) ? null : lastSync },
                { "pendingActions", queue.Count },
                { "conflicts", conflictList.ToArray() },
                { "trayAvailable", tray != null },
                { "traySupported", true },
                { "startupSupported", true },
                { "appLockSupported", WindowsHello.IsAvailable() },
                { "closedRemindersSupported", false },
                { "notificationPermission", "granted" },
                { "update", update },
                { "lastUpdateCheckAt", string.IsNullOrEmpty(lastUpdateCheckAt) ? null : lastUpdateCheckAt },
                { "lastSyncError", string.IsNullOrEmpty(syncError) ? null : syncError }
            };
            return new Dictionary<string, object>
            {
                { "platform", "windows" },
                { "version", Program.AppVersion },
                { "settings", settings.ToBridgeSettings() },
                { "status", status }
            };
        }
    }
}
