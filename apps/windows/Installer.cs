using System;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

namespace CodePulseSetup
{
    static class Program
    {
        public const string AppName = "CODEPULSE";
        public const string AppVersion = "1.1.0";
        public const string ExeName = "CODEPULSE.exe";
        public const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\CODEPULSE";

        private static readonly string[] PayloadFiles =
        {
            "CODEPULSE.exe",
            "Microsoft.Web.WebView2.Core.dll",
            "Microsoft.Web.WebView2.WinForms.dll",
            "WebView2Loader.dll",
            "uninstall.exe"
        };

        public static string DefaultDir()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "Programs",
                AppName);
        }

        public static string DesktopShortcut()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),
                AppName + ".lnk");
        }

        public static string StartMenuShortcut()
        {
            return Path.Combine(
                Environment.GetFolderPath(Environment.SpecialFolder.Programs),
                AppName + ".lnk");
        }

        [STAThread]
        static int Main(string[] args)
        {
            bool silent = false;
            string dir = DefaultDir();
            foreach (string arg in args)
            {
                if (arg == "--silent" || arg == "/S") silent = true;
                else if (arg.StartsWith("--dir=", StringComparison.OrdinalIgnoreCase)) dir = arg.Substring(6).Trim('"');
            }
            if (silent)
            {
                try
                {
                    Install(dir, delegate(string message) { });
                    return 0;
                }
                catch
                {
                    return 1;
                }
            }
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new SetupForm(dir));
            return 0;
        }

        public static void Install(string dir, Action<string> progress)
        {
            progress("Copying files...");
            Directory.CreateDirectory(dir);
            Assembly assembly = Assembly.GetExecutingAssembly();
            foreach (string file in PayloadFiles)
            {
                string resourceName = file + ".gz";
                using (Stream resource = assembly.GetManifestResourceStream(resourceName))
                {
                    if (resource == null) throw new InvalidOperationException("Missing installer file: " + file);
                    string target = Path.Combine(dir, file);
                    using (GZipStream gzip = new GZipStream(resource, CompressionMode.Decompress))
                    using (FileStream output = new FileStream(target, FileMode.Create, FileAccess.Write, FileShare.None))
                    {
                        gzip.CopyTo(output);
                    }
                }
            }

            progress("Creating shortcuts...");
            string exePath = Path.Combine(dir, ExeName);
            CreateShortcut(DesktopShortcut(), exePath, dir);
            CreateShortcut(StartMenuShortcut(), exePath, dir);

            progress("Registering application...");
            long bytes = 0;
            foreach (string file in PayloadFiles)
            {
                FileInfo info = new FileInfo(Path.Combine(dir, file));
                if (info.Exists) bytes += info.Length;
            }
            using (RegistryKey key = Registry.CurrentUser.CreateSubKey(UninstallKey))
            {
                key.SetValue("DisplayName", AppName);
                key.SetValue("DisplayVersion", AppVersion);
                key.SetValue("Publisher", AppName);
                key.SetValue("InstallLocation", dir);
                key.SetValue("DisplayIcon", exePath + ",0");
                key.SetValue("UninstallString", "\"" + Path.Combine(dir, "uninstall.exe") + "\"");
                key.SetValue("NoModify", 1, RegistryValueKind.DWord);
                key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                key.SetValue("EstimatedSize", (int)Math.Max(1, bytes / 1024), RegistryValueKind.DWord);
            }
            progress("Installed.");
        }

        private static void CreateShortcut(string shortcutPath, string targetPath, string workingDir)
        {
            string parent = Path.GetDirectoryName(shortcutPath);
            if (!string.IsNullOrEmpty(parent)) Directory.CreateDirectory(parent);
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            if (shellType == null) return;
            object shell = Activator.CreateInstance(shellType);
            object link = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { shortcutPath });
            Type linkType = link.GetType();
            linkType.InvokeMember("TargetPath", BindingFlags.SetProperty, null, link, new object[] { targetPath });
            linkType.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, link, new object[] { workingDir });
            linkType.InvokeMember("IconLocation", BindingFlags.SetProperty, null, link, new object[] { targetPath + ",0" });
            linkType.InvokeMember("Description", BindingFlags.SetProperty, null, link, new object[] { "CODEPULSE" });
            linkType.InvokeMember("Save", BindingFlags.InvokeMethod, null, link, null);
        }
    }

    public class SetupForm : Form
    {
        private readonly string installDir;
        private readonly Label titleLabel = new Label();
        private readonly Label infoLabel = new Label();
        private readonly TextBox dirBox = new TextBox();
        private readonly Label statusLabel = new Label();
        private readonly Button actionButton = new Button();
        private readonly Button closeButton = new Button();
        private readonly CheckBox launchBox = new CheckBox();
        private bool installed;

        public SetupForm(string dir)
        {
            installDir = dir;
            Text = "CODEPULSE Setup";
            ClientSize = new Size(460, 220);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            MinimizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            Font = new Font("Segoe UI", 9F);
            try
            {
                Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
            }
            catch
            {
            }

            titleLabel.Text = "Install CODEPULSE " + Program.AppVersion;
            titleLabel.Font = new Font("Segoe UI", 13F, FontStyle.Bold);
            titleLabel.SetBounds(20, 18, 420, 26);

            infoLabel.Text = "The app is installed for your user account. Admin rights are not needed.";
            infoLabel.SetBounds(20, 50, 420, 20);

            Label dirLabel = new Label();
            dirLabel.Text = "Install folder";
            dirLabel.SetBounds(20, 84, 420, 18);

            dirBox.Text = installDir;
            dirBox.ReadOnly = true;
            dirBox.SetBounds(20, 104, 420, 23);

            statusLabel.Text = "Ready to install.";
            statusLabel.SetBounds(20, 138, 300, 20);

            actionButton.Text = "Install";
            actionButton.SetBounds(276, 168, 80, 28);
            actionButton.Click += OnAction;

            closeButton.Text = "Cancel";
            closeButton.SetBounds(360, 168, 80, 28);
            closeButton.Click += OnClose;

            launchBox.Text = "Launch CODEPULSE";
            launchBox.Checked = true;
            launchBox.Visible = false;
            launchBox.SetBounds(20, 172, 200, 22);

            Controls.Add(titleLabel);
            Controls.Add(infoLabel);
            Controls.Add(dirLabel);
            Controls.Add(dirBox);
            Controls.Add(statusLabel);
            Controls.Add(launchBox);
            Controls.Add(actionButton);
            Controls.Add(closeButton);
        }

        private void OnAction(object sender, EventArgs e)
        {
            if (installed)
            {
                if (launchBox.Checked)
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo(Path.Combine(installDir, Program.ExeName)) { WorkingDirectory = installDir, UseShellExecute = true });
                    }
                    catch
                    {
                    }
                }
                Close();
                return;
            }
            actionButton.Enabled = false;
            closeButton.Enabled = false;
            ThreadPool.QueueUserWorkItem(delegate
            {
                try
                {
                    Program.Install(installDir, delegate(string message)
                    {
                        try { BeginInvoke((Action)delegate { statusLabel.Text = message; }); }
                        catch { }
                    });
                    BeginInvoke((Action)delegate
                    {
                        installed = true;
                        statusLabel.Text = "CODEPULSE " + Program.AppVersion + " is installed.";
                        actionButton.Text = "Finish";
                        actionButton.Enabled = true;
                        closeButton.Visible = false;
                        launchBox.Visible = true;
                    });
                }
                catch (Exception ex)
                {
                    BeginInvoke((Action)delegate
                    {
                        statusLabel.Text = "Install failed.";
                        actionButton.Text = "Install";
                        actionButton.Enabled = true;
                        closeButton.Enabled = true;
                        MessageBox.Show(this, "CODEPULSE could not be installed.\n\n" + ex.Message, "CODEPULSE Setup", MessageBoxButtons.OK, MessageBoxIcon.Error);
                    });
                }
            });
        }

        private void OnClose(object sender, EventArgs e)
        {
            Close();
        }
    }
}
