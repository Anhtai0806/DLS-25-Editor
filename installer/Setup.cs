using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;
using Microsoft.Win32;
using System.Drawing;
using System.Collections.Generic;
using System.ComponentModel;

class Setup {
    internal static void RunWithProgress(Action<Action<string>, Func<string, bool>> work) {
        using (var form = new Form())
        using (var worker = new BackgroundWorker()) {
            form.Text = "DLS25 Setup - Dang cai dat / cap nhat";
            form.ClientSize = new Size(620, 125);
            form.StartPosition = FormStartPosition.CenterScreen;
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.MaximizeBox = false; form.MinimizeBox = false;
            var status = new Label { Left = 15, Top = 15, Width = 590, Height = 45, Text = "Dang chuan bi..." };
            var bar = new ProgressBar { Left = 15, Top = 65, Width = 590, Style = ProgressBarStyle.Marquee };
            form.Controls.AddRange(new Control[] { status, bar });
            Exception failure = null;
            bool finished = false;
            worker.WorkerReportsProgress = true;
            worker.DoWork += (sender, e) => work(message => worker.ReportProgress(0, message),
                message => (bool)form.Invoke(new Func<bool>(() =>
                    MessageBox.Show(form, message, "Dong editor de cap nhat", MessageBoxButtons.RetryCancel, MessageBoxIcon.Information) == DialogResult.Retry)));
            worker.ProgressChanged += (sender, e) => status.Text = (string)e.UserState;
            worker.RunWorkerCompleted += (sender, e) => { failure = e.Error; finished = true; form.Close(); };
            form.FormClosing += (sender, e) => { if (!finished) e.Cancel = true; };
            form.Shown += (sender, e) => worker.RunWorkerAsync();
            form.ShowDialog();
            if (failure != null) throw failure;
        }
    }
    internal static bool IsInstallation(string target) {
        if (!Directory.Exists(target)) return false;
        string marker = Path.Combine(target, ".dls25-editor-install");
        return File.Exists(marker) ? File.ReadAllText(marker) == "DLS25Editor-install-v1" :
            File.Exists(Path.Combine(target, "editor.py")) &&
            File.Exists(Path.Combine(target, "Chay_ung_dung.bat")) &&
            File.Exists(Path.Combine(target, @"runtime\python\python.exe"));
    }
    internal static void CheckFolder(string target) {
        if (Directory.Exists(target) && !IsInstallation(target))
            throw new Exception("Thu muc da ton tai nhung khong phai DLS25 Editor: " + target);
        for (string path = Path.GetFullPath(target); path != null; path = Path.GetDirectoryName(path)) {
            if ((Directory.Exists(path) || File.Exists(path)) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                throw new Exception("Khong cai dat qua lien ket thu muc: " + path);
        }
    }
    internal static bool IsUserData(string relative) {
        string[] parts = relative.Split(Path.DirectorySeparatorChar, Path.AltDirectorySeparatorChar);
        int index = parts.Length > 1 && String.Equals(parts[0], "DLS25_Editor", StringComparison.OrdinalIgnoreCase) ? 1 : 0;
        return String.Equals(parts[index], "backups", StringComparison.OrdinalIgnoreCase) ||
            String.Equals(parts[index], "data", StringComparison.OrdinalIgnoreCase);
    }
    internal static void StopBundledAdb(string target) {
        string adb = Path.Combine(Path.GetFullPath(target), @"runtime\platform-tools\adb.exe");
        foreach (var process in Process.GetProcessesByName("adb")) {
            using (process) {
                string executable;
                try { executable = process.MainModule.FileName; }
                catch (System.ComponentModel.Win32Exception) { continue; }
                catch (InvalidOperationException) { continue; }
                if (!String.Equals(executable, adb, StringComparison.OrdinalIgnoreCase)) continue;
                process.Kill();
                if (!process.WaitForExit(5000)) throw new IOException("Khong the dung ADB. Hay dong cac cong cu ADB roi thu lai.");
            }
        }
    }
    internal static void WaitForWritableFile(string destination, Func<string, bool> retryLockedFile) {
        if (!File.Exists(destination)) return;
        while (true) {
            try {
                using (File.Open(destination, FileMode.Open, FileAccess.ReadWrite, FileShare.None)) { }
                break;
            } catch (IOException error) {
                string message = "Tep dang duoc su dung: " + destination +
                    "\nHay cho thao tac trong editor hoan tat, luu thay doi va dong DLS25 Editor (ke ca cua so dong lenh)." +
                    "\nNeu da dong editor, mo Task Manager de dong python.exe/pythonw.exe thuoc thu muc cai dat nay." +
                    "\nSau do bam Retry de tiep tuc cap nhat, hoac Cancel de huy. Ban cu chua bi thay doi.";
                if (retryLockedFile == null) throw new IOException(message, error);
                if (!retryLockedFile(message)) throw new OperationCanceledException();
            }
        }
    }
    internal static void Install(string archive, string target, string workspace, Func<string, bool> retryLockedFile = null, Action<string> progress = null) {
        if (progress == null) progress = message => { };
        CheckFolder(target);
        string staged = Path.Combine(workspace, "staged");
        string rollback = Path.Combine(workspace, "rollback");
        progress("Dang giai nen bo cai. Vui long cho...");
        ZipFile.ExtractToDirectory(archive, staged);
        File.WriteAllText(Path.Combine(staged, ".dls25-editor-install"), "DLS25Editor-install-v1");
        // Let the user finish editor operations before stopping its ADB server.
        progress("Dang kiem tra editor va cac tep dang duoc su dung...");
        WaitForWritableFile(Path.Combine(target, @"runtime\python\python.exe"), retryLockedFile);
        WaitForWritableFile(Path.Combine(target, @"runtime\python\pythonw.exe"), retryLockedFile);
        StopBundledAdb(target);
        var files = new List<string>();
        progress("Dang kiem tra va sao luu tep cu...");
        foreach (string source in Directory.GetFiles(staged, "*", SearchOption.AllDirectories)) {
            string relative = source.Substring(staged.Length + 1);
            if (IsUserData(relative)) continue;
            string destination = Path.Combine(target, relative);
            // Check every destination before replacing anything, including locked runtime files.
            for (string path = destination; path != null; path = Path.GetDirectoryName(path)) {
                if ((Directory.Exists(path) || File.Exists(path)) && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
                    throw new IOException("Khong cap nhat qua lien ket: " + path);
            }
            if (Directory.Exists(destination)) throw new IOException("Tep bi trung voi thu muc: " + destination);
            if (File.Exists(destination)) {
                WaitForWritableFile(destination, retryLockedFile);
                string saved = Path.Combine(rollback, relative);
                Directory.CreateDirectory(Path.GetDirectoryName(saved));
                File.Copy(destination, saved);
            }
            files.Add(relative);
            if (files.Count % 100 == 0) progress("Dang kiem tra va sao luu tep cu: " + files.Count + " tep");
        }
        var changed = new List<string>();
        try {
            progress("Dang cap nhat " + files.Count + " tep...");
            foreach (string relative in files) {
                string destination = Path.Combine(target, relative);
                Directory.CreateDirectory(Path.GetDirectoryName(destination));
                changed.Add(relative);
                File.Copy(Path.Combine(staged, relative), destination, true);
                if (changed.Count % 100 == 0) progress("Dang cap nhat: " + changed.Count + "/" + files.Count + " tep");
            }
        } catch {
            progress("Dang khoi phuc tep cu...");
            try {
                foreach (string relative in changed) {
                    string destination = Path.Combine(target, relative);
                    string saved = Path.Combine(rollback, relative);
                    if (File.Exists(saved)) File.Copy(saved, destination, true);
                    else if (File.Exists(destination)) File.Delete(destination);
                }
            } catch (Exception error) {
                File.WriteAllText(Path.Combine(workspace, "keep-backup"), error.Message);
                throw new IOException("Khong the khoi phuc day du. Ban sao tep cu tai: " + rollback, error);
            }
            throw;
        }
    }
    internal static string ChooseFolder() {
        using (var form = new Form())
        using (var folder = new FolderBrowserDialog()) {
            form.Text = "DLS25 Editor - Chon thu muc cai dat";
            form.ClientSize = new Size(620, 145);
            form.FormBorderStyle = FormBorderStyle.FixedDialog;
            form.StartPosition = FormStartPosition.CenterScreen;
            form.MaximizeBox = false; form.MinimizeBox = false;
            folder.Description = "Chon thu muc chua DLS25Editor";
            folder.SelectedPath = Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData);
            folder.ShowNewFolderButton = true;
            var label = new Label { Text = "Thu muc cai dat (bam vao duong dan de chon lai):", Left = 15, Top = 15, Width = 570 };
            var path = new TextBox { Left = 15, Top = 40, Width = 470, ReadOnly = true };
            var browse = new Button { Text = "Chon...", Left = 495, Top = 38, Width = 105 };
            var install = new Button { Text = "Cai dat", Left = 385, Top = 90, Width = 105 };
            var cancel = new Button { Text = "Huy", Left = 495, Top = 90, Width = 105, DialogResult = DialogResult.Cancel };
            Action refresh = () => {
                path.Text = Path.Combine(folder.SelectedPath, "DLS25Editor");
                install.Text = IsInstallation(path.Text) ? "Cap nhat" : "Cai dat";
            };
            EventHandler choose = (sender, e) => { if (folder.ShowDialog(form) == DialogResult.OK) refresh(); };
            path.Click += choose; browse.Click += choose;
            install.Click += (sender, e) => {
                try { CheckFolder(path.Text); form.DialogResult = DialogResult.OK; form.Close(); }
                catch (Exception error) { MessageBox.Show(form, error.Message, "DLS25 Setup"); }
            };
            form.Controls.AddRange(new Control[] { label, path, browse, install, cancel });
            form.AcceptButton = install; form.CancelButton = cancel; refresh();
            return form.ShowDialog() == DialogResult.OK ? path.Text : null;
        }
    }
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
        string target = null;
        string workspace = Path.Combine(Path.GetTempPath(), "DLS25-setup-" + Guid.NewGuid().ToString("N"));
        string temp = Path.Combine(workspace, "payload.zip");
        string log = workspace + ".log";
        try {
            using (var existing = Registry.CurrentUser.OpenSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\DLS25Editor")) {
                string previous = existing == null ? null : existing.GetValue("InstallLocation") as string;
                if (!String.IsNullOrEmpty(previous) && Directory.Exists(previous))
                    target = previous;
            }
            if (target == null) target = ChooseFolder();
            if (target == null) return;
            CheckFolder(target);
            bool updating = Directory.Exists(target);
            string action = updating ? "Cap nhat" : "Cai";
            if (MessageBox.Show(action + " DLS25 Editor tai " + target + "?\nDong editor va cac cong cu ADB truoc khi tiep tuc.\nGiu nguyen du lieu va ban sao luu. Can vai GB dung luong trong.", "DLS25 Setup", MessageBoxButtons.OKCancel) != DialogResult.OK) return;
            Directory.CreateDirectory(workspace);
            RunWithProgress((report, retry) => {
                Action<string> progress = message => {
                    File.AppendAllText(log, DateTime.Now.ToString("s") + " " + message + Environment.NewLine);
                    report(message);
                };
                progress("Dang doc du lieu tu file setup...");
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
                Install(temp, target, workspace, retry, progress);
                progress("Dang dang ky ung dung voi Windows...");
                Register(target);
                progress("Hoan tat.");
            });
            MessageBox.Show((updating ? "Da cap nhat xong." : "Da cai xong.") + " Chay Chay_ung_dung.bat de mo editor, Go_cai_dat.bat de go.\nCan tu cai game debug tuong thich voi khoa ky di kem.", "DLS25 Setup");
            Process.Start("explorer.exe", target);
        } catch (OperationCanceledException) { }
        catch (Exception e) {
            try { File.AppendAllText(log, e.ToString() + Environment.NewLine); } catch { }
            MessageBox.Show(e.Message + "\nNhat ky loi: " + log, "Khong the cai dat", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
        finally { if (Directory.Exists(workspace) && !File.Exists(Path.Combine(workspace, "keep-backup"))) Directory.Delete(workspace, true); }
    }
}
