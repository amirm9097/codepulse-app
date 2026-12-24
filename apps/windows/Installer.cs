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
        public const string AppVersion = "1.2.0";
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
            bool createDesktopShortcut = true;
            string dir = DefaultDir();
            foreach (string arg in args)
            {
                if (arg == "--silent" || arg == "/S") silent = true;
                else if (arg == "--no-desktop-shortcut") createDesktopShortcut = false;
                else if (arg.StartsWith("--dir=", StringComparison.OrdinalIgnoreCase)) dir = arg.Substring(6).Trim('"');
            }
            if (silent)
            {
                try
                {
                    Install(dir, createDesktopShortcut, 0, delegate(string message, int percent) { });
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

        public static void Install(string dir, bool createDesktopShortcut, int stepDelayMs, Action<string, int> progress)
        {
            Step(progress, "Preparing install folder...", 4, stepDelayMs);
            Directory.CreateDirectory(dir);
            Assembly assembly = Assembly.GetExecutingAssembly();
            int index = 0;
            foreach (string file in PayloadFiles)
            {
                index++;
                Step(progress, "Copying " + file + "...", 4 + (index * 60 / PayloadFiles.Length), stepDelayMs);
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
                if (stepDelayMs > 0) Thread.Sleep(stepDelayMs);
            }

            Step(progress, "Creating shortcuts...", 74, stepDelayMs);
            string exePath = Path.Combine(dir, ExeName);
            if (createDesktopShortcut) CreateShortcut(DesktopShortcut(), exePath, dir);
            CreateShortcut(StartMenuShortcut(), exePath, dir);

            Step(progress, "Registering application...", 88, stepDelayMs);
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
            using (RegistryKey protocol = Registry.CurrentUser.CreateSubKey(@"Software\Classes\codepulse"))
            {
                protocol.SetValue("", "URL:CODEPULSE Protocol");
                protocol.SetValue("URL Protocol", "");
                using (RegistryKey command = protocol.CreateSubKey(@"shell\open\command"))
                {
                    command.SetValue("", "\"" + exePath + "\" \"%1\"");
                }
            }
            Step(progress, "Finishing...", 100, stepDelayMs);
        }

        private static void Step(Action<string, int> progress, string message, int percent, int delayMs)
        {
            progress(message, percent);
            if (delayMs > 0) Thread.Sleep(delayMs);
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
        private readonly Label titleLabel = new Label();
        private readonly Label infoLabel = new Label();
        private readonly TextBox dirBox = new TextBox();
        private readonly Button browseButton = new Button();
        private readonly CheckBox desktopBox = new CheckBox();
        private readonly Label statusLabel = new Label();
        private readonly ProgressBar progressBar = new ProgressBar();
        private readonly Button actionButton = new Button();
        private readonly Button closeButton = new Button();
        private readonly CheckBox launchBox = new CheckBox();
        private bool installed;

        public SetupForm(string dir)
        {
            Text = "CODEPULSE Setup";
            ClientSize = new Size(480, 300);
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
            titleLabel.SetBounds(20, 18, 440, 26);

            infoLabel.Text = "The app is installed for your user account. Admin rights are not needed.";
            infoLabel.SetBounds(20, 50, 440, 20);

            Label dirLabel = new Label();
            dirLabel.Text = "Install folder";
            dirLabel.SetBounds(20, 84, 440, 18);

            dirBox.Text = dir;
            dirBox.SetBounds(20, 104, 344, 23);

            browseButton.Text = "Browse...";
            browseButton.SetBounds(372, 102, 88, 26);
            browseButton.Click += OnBrowse;

            desktopBox.Text = "Create a desktop shortcut";
            desktopBox.Checked = true;
            desktopBox.SetBounds(20, 138, 300, 22);

            statusLabel.Text = "Ready to install.";
            statusLabel.SetBounds(20, 168, 440, 20);

            progressBar.Minimum = 0;
            progressBar.Maximum = 100;
            progressBar.Value = 0;
            progressBar.SetBounds(20, 192, 440, 18);

            actionButton.Text = "Install";
            actionButton.SetBounds(292, 248, 84, 28);
            actionButton.Click += OnAction;

            closeButton.Text = "Cancel";
            closeButton.SetBounds(384, 248, 76, 28);
            closeButton.Click += OnClose;

            launchBox.Text = "Launch CODEPULSE";
            launchBox.Checked = true;
            launchBox.Visible = false;
            launchBox.SetBounds(20, 252, 220, 22);

            Controls.Add(titleLabel);
            Controls.Add(infoLabel);
            Controls.Add(dirLabel);
            Controls.Add(dirBox);
            Controls.Add(browseButton);
            Controls.Add(desktopBox);
            Controls.Add(statusLabel);
            Controls.Add(progressBar);
            Controls.Add(launchBox);
            Controls.Add(actionButton);
            Controls.Add(closeButton);
        }

        private void OnBrowse(object sender, EventArgs e)
        {
            using (FolderBrowserDialog dialog = new FolderBrowserDialog())
            {
                dialog.Description = "Choose the folder where CODEPULSE will be installed.";
                dialog.ShowNewFolderButton = true;
                string current = dirBox.Text.Trim();
                if (current.Length > 0 && Directory.Exists(current)) dialog.SelectedPath = current;
                else dialog.SelectedPath = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                if (dialog.ShowDialog(this) == DialogResult.OK)
                {
                    dirBox.Text = Path.Combine(dialog.SelectedPath, Program.AppName);
                }
            }
        }

        private void OnAction(object sender, EventArgs e)
        {
            if (installed)
            {
                if (launchBox.Checked)
                {
                    try
                    {
                        Process.Start(new ProcessStartInfo(Path.Combine(dirBox.Text.Trim(), Program.ExeName)) { WorkingDirectory = dirBox.Text.Trim(), UseShellExecute = true });
                    }
                    catch
                    {
                    }
                }
                Close();
                return;
            }
            string targetDir = dirBox.Text.Trim();
            if (targetDir.Length == 0)
            {
                MessageBox.Show(this, "Choose an install folder.", "CODEPULSE Setup", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                return;
            }
            bool createDesktopShortcut = desktopBox.Checked;
            actionButton.Enabled = false;
            closeButton.Enabled = false;
            dirBox.ReadOnly = true;
            browseButton.Enabled = false;
            desktopBox.Enabled = false;
            progressBar.Value = 0;
            ThreadPool.QueueUserWorkItem(delegate
            {
                try
                {
                    Program.Install(targetDir, createDesktopShortcut, 700, delegate(string message, int percent)
                    {
                        try
                        {
                            BeginInvoke((Action)delegate
                            {
                                statusLabel.Text = message;
                                int value = Math.Max(0, Math.Min(100, percent));
                                progressBar.Value = value;
                            });
                        }
                        catch
                        {
                        }
                    });
                    BeginInvoke((Action)delegate
                    {
                        installed = true;
                        progressBar.Value = 100;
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
                        dirBox.ReadOnly = false;
                        browseButton.Enabled = true;
                        desktopBox.Enabled = true;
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
