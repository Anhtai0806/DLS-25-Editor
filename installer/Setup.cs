using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Windows.Forms;

class Setup {
    [STAThread] static void Main() {
        string target = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "DLS25Editor");
        string temp = Path.Combine(Path.GetTempPath(), "DLS25-setup-" + Guid.NewGuid().ToString("N") + ".zip");
        try {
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
            MessageBox.Show("Da cai xong. Chay Chay_ung_dung.bat de mo editor, Go_cai_dat.bat de go.\nCan tu cai game debug tuong thich va cung cap dung debug.keystore.", "DLS25 Setup");
            Process.Start("explorer.exe", target);
        } catch (Exception e) { MessageBox.Show(e.Message, "Khong the cai dat", MessageBoxButtons.OK, MessageBoxIcon.Error); }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }
}
