using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
using Microsoft.Win32;

namespace CodePulseUninstall
{
    static class Program
    {
        private const string AppName = "CODEPULSE";
        private const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\CODEPULSE";

        [STAThread]
        static int Main(string[] args)
        {
            bool silent = Array.IndexOf(args, "--silent") >= 0;
            string dir = Path.GetDirectoryName(Application.ExecutablePath);
            try
            {
                string desktop = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), AppName + ".lnk");
                string startMenu = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs), AppName + ".lnk");
                if (File.Exists(desktop)) File.Delete(desktop);
                if (File.Exists(startMenu)) File.Delete(startMenu);
                Registry.CurrentUser.DeleteSubKeyTree(UninstallKey, false);
                Registry.CurrentUser.DeleteSubKeyTree(@"Software\Classes\codepulse", false);
                using (RegistryKey run = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Run", true))
                {
                    if (run != null) run.DeleteValue("CODEPULSE", false);
                }
                if (!silent)
                {
                    MessageBox.Show("CODEPULSE was removed from your computer.", "CODEPULSE", MessageBoxButtons.OK, MessageBoxIcon.Information);
                }
                ProcessStartInfo info = new ProcessStartInfo(
                    "cmd.exe",
                    "/c timeout /t 1 /nobreak >nul & rmdir /s /q \"" + dir + "\"");
                info.CreateNoWindow = true;
                info.UseShellExecute = false;
                info.WorkingDirectory = Path.GetTempPath();
                Process.Start(info);
                return 0;
            }
            catch (Exception ex)
            {
                if (!silent)
                {
                    MessageBox.Show("CODEPULSE could not be removed.\n\n" + ex.Message, "CODEPULSE", MessageBoxButtons.OK, MessageBoxIcon.Error);
                }
                return 1;
            }
        }
    }
}
