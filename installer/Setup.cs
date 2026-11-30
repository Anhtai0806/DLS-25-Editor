using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;
using Microsoft.Win32;

class Setup {
    internal static void Register(string target) {
        using (var key = Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\DLS25Editor")) {
            key.SetValue("DisplayName", "DLS25 Editor");
            key.SetValue("Publisher", "DLS25 Editor");
            key.SetValue("DisplayVersion", "1.0");
            key.SetValue("InstallLocation", target);
            key.SetValue("UninstallString", "\"" + Path.Combine(Environment.SystemDirectory, @"WindowsPowerShell\v1.0\powershell.exe") + "\" -NoProfile -ExecutionPolicy Bypass -File \"" + Path.Combine(target, "uninstall.ps1") + "\"");
            key.SetValue("NoModify", 1, RegistryValueKind.DWord);
            key.SetValue("NoRepair", 1, RegistryValueKind.DWord);
        }
    }
    [STAThread] static void Main() {
        string target;
        string temp = Path.Combine(Path.GetTempPath(), "DLS25-setup-" + Guid.NewGuid().ToString("N") + ".zip");
        try {
            using (var existing = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\DLS25Editor")) {
                string previous = existing == null ? null : existing.GetValue("InstallLocation") as string;
                if (!String.IsNullOrEmpty(previous) && Directory.Exists(previous))
                    throw new Exception("DLS25 Editor da duoc cai tai: " + previous + "\nHay go ban cu truoc khi cai lai.");
            }
            using (var folder = new FolderBrowserDialog()) {
                folder.Description = "Chon thu muc de cai DLS25 Editor. Mot thu muc DLS25Editor se duoc tao ben trong.";
                folder.SelectedPath = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
                folder.ShowNewFolderButton = true;
                if (folder.ShowDialog() != DialogResult.OK) return;
                target = Path.Combine(folder.SelectedPath, "DLS25Editor");
            }
            if (Directory.Exists(target)) throw new Exception("Thu muc cai dat da ton tai: " + target + "\nHay sao luu du lieu va doi ten thu muc nay truoc khi cai.");
            if (MessageBox.Show("Cai DLS25 Editor vao " + target + "?\nCan vai GB dung luong trong.", "DLS25 Setup", MessageBoxButtons.OKCancel) != DialogResult.OK) return;
            using (var input = File.OpenRead(Application.ExecutablePath)) {
                input.Seek(-8, SeekOrigin.End);
                byte[] length = new byte[8]; input.Read(length, 0, 8);
                long size = BitConverter.ToInt64(length, 0);
                if (size <= 0 || size > input.Length - 8) throw new Exception("Bo cai khong hop le.");
                input.Seek(-8 - size, SeekOrigin.End);
                using (var output = File.Create(temp)) {
                    byte[] buffer = new byte[1024 * 1024];
                    while (size > 0) { int n = input.Read(buffer, 0, (int)Math.Min(size, buffer.Length)); if (n == 0) throw new EndOfStreamException(); output.Write(buffer, 0, n); size -= n; }
                }
            }
            ZipFile.ExtractToDirectory(temp, target);
            File.WriteAllText(Path.Combine(target, ".dls25-editor-install"), "DLS25Editor-install-v1");
            Register(target);
            MessageBox.Show("Da cai xong. Chay Chay_ung_dung.bat de mo editor, Go_cai_dat.bat de go.\nCan tu cai game debug tuong thich va cung cap dung debug.keystore.", "DLS25 Setup");
            Process.Start("explorer.exe", target);
        } catch (Exception e) { MessageBox.Show(e.Message, "Khong the cai dat", MessageBoxButtons.OK, MessageBoxIcon.Error); }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }
}
