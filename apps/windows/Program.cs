using System;
using System.Diagnostics;
using System.Drawing;
using System.Net;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace CodePulse
{
    static class Program
    {
        public const string DefaultUrl = "https://codepulse-app-ten.vercel.app";
        public const string AppVersion = "1.1.0";

        [STAThread]
        static void Main(string[] args)
        {
            string url = Environment.GetEnvironmentVariable("CODEPULSE_URL");
            if (string.IsNullOrWhiteSpace(url)) url = DefaultUrl;
            foreach (string arg in args)
            {
                if (arg.StartsWith("--url=", StringComparison.OrdinalIgnoreCase)) url = arg.Substring(6);
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new MainForm(url.Trim()));
        }
    }

    public class MainForm : Form
    {
        private readonly string startUrl;
        private readonly WebView2 web = new WebView2();
        private readonly Panel updateBar = new Panel();
        private readonly LinkLabel updateLink = new LinkLabel();

        public MainForm(string url)
        {
            startUrl = url;
            Text = "CODEPULSE";
            Width = 1280;
            Height = 820;
            MinimumSize = new Size(360, 480);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(8, 11, 9);
            try
            {
                Icon = System.Drawing.Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch
            {
            }
            web.DefaultBackgroundColor = Color.FromArgb(8, 11, 9);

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
            updateLink.LinkClicked += OnUpdateClick;
            updateBar.Controls.Add(updateLink);

            web.Dock = DockStyle.Fill;
            web.Margin = new Padding(0);

            TableLayoutPanel layout = new TableLayoutPanel();
            layout.Dock = DockStyle.Fill;
            layout.ColumnCount = 1;
            layout.RowCount = 2;
            layout.ColumnStyles.Add(new ColumnStyle(SizeType.Percent, 100f));
            layout.RowStyles.Add(new RowStyle(SizeType.AutoSize));
            layout.RowStyles.Add(new RowStyle(SizeType.Percent, 100f));
            layout.Controls.Add(updateBar, 0, 0);
            layout.Controls.Add(web, 0, 1);
            Controls.Add(layout);

            Load += OnLoad;
        }

        private async void OnLoad(object sender, EventArgs e)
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
                core.Settings.IsStatusBarEnabled = false;
                core.Settings.AreDefaultContextMenusEnabled = true;
                core.DocumentTitleChanged += delegate
                {
                    Text = string.IsNullOrEmpty(core.DocumentTitle) ? "CODEPULSE" : core.DocumentTitle;
                };
                core.NewWindowRequested += delegate(object s, CoreWebView2NewWindowRequestedEventArgs args)
                {
                    args.Handled = true;
                    OpenExternal(args.Uri);
                };
                core.NavigationStarting += delegate(object s, CoreWebView2NavigationStartingEventArgs args)
                {
                    if (!IsInternal(args.Uri))
                    {
                        args.Cancel = true;
                        OpenExternal(args.Uri);
                    }
                };
                web.Source = new Uri(startUrl);
                CheckForUpdate();
            }
            catch (Exception ex)
            {
                MessageBox.Show(
                    "CODEPULSE could not start.\n\n" + ex.Message + "\n\nInstall the Microsoft Edge WebView2 Runtime and try again.",
                    "CODEPULSE",
                    MessageBoxButtons.OK,
                    MessageBoxIcon.Error);
                Close();
            }
        }

        private void CheckForUpdate()
        {
            ThreadPool.QueueUserWorkItem(delegate
            {
                string latest;
                try
                {
                    Uri versionUri = new Uri(new Uri(startUrl), "/downloads/version.txt");
                    using (WebClient client = new WebClient())
                    {
                        client.Headers["Cache-Control"] = "no-cache";
                        latest = client.DownloadString(versionUri).Trim();
                    }
                }
                catch
                {
                    return;
                }
                if (latest.Length == 0 || latest.Length > 20 || !char.IsDigit(latest[0])) return;
                if (CompareVersions(latest, Program.AppVersion) <= 0) return;
                try
                {
                    BeginInvoke((Action)delegate { ShowUpdate(latest); });
                }
                catch
                {
                }
            });
        }

        private void ShowUpdate(string latest)
        {
            updateLink.Text = "New CODEPULSE version " + latest + " is available - click here to download";
            updateBar.Visible = true;
        }

        private void OnUpdateClick(object sender, LinkLabelLinkClickedEventArgs e)
        {
            try
            {
                OpenExternal(new Uri(new Uri(startUrl), "/#download").ToString());
            }
            catch
            {
            }
        }

        private static int CompareVersions(string a, string b)
        {
            string[] pa = a.Split('.');
            string[] pb = b.Split('.');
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
    }
}
