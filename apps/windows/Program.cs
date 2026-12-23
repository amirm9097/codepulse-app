using System;
using System.Diagnostics;
using System.Drawing;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace CodePulse
{
    static class Program
    {
        public const string DefaultUrl = "https://codepulse-app-ten.vercel.app";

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

        public MainForm(string url)
        {
            startUrl = url;
            Text = "CODEPULSE";
            Width = 1280;
            Height = 820;
            MinimumSize = new Size(360, 480);
            StartPosition = FormStartPosition.CenterScreen;
            BackColor = Color.FromArgb(8, 11, 9);
            web.Dock = DockStyle.Fill;
            Controls.Add(web);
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
