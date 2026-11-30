import pathlib
import shutil
import subprocess
import tempfile
import unittest
import winreg


class UninstallTest(unittest.TestCase):
    def test_failed_removal_keeps_uninstaller_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            root.mkdir()
            marker = root / '.dls25-editor-install'
            marker.write_text('DLS25Editor-install-v1')
            script = root / 'uninstall.ps1'
            shutil.copy2(pathlib.Path(__file__).with_name('uninstall.ps1'), script)
            locked = root / 'locked.txt'
            locked.write_text('locked')
            with locked.open('rb'):
                result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Yes'], capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertTrue(marker.exists())
                self.assertTrue(script.exists())

    def test_stops_only_bundled_adb_before_deleting(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            root = parent / 'DLS25Editor'
            adb = root / 'runtime' / 'platform-tools' / 'adb.exe'
            adb.parent.mkdir(parents=True)
            (root / '.dls25-editor-install').write_text('DLS25Editor-install-v1')
            script = root / 'uninstall.ps1'
            shutil.copy2(pathlib.Path(__file__).with_name('uninstall.ps1'), script)
            source = parent / 'sleeper.cs'
            source.write_text('class Sleeper { static void Main() { System.Threading.Thread.Sleep(120000); } }')
            csc = pathlib.Path(r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe')
            subprocess.run([str(csc), '/nologo', '/out:' + str(adb), str(source)], check=True)
            other_dir = parent / 'other'
            other_dir.mkdir()
            other_adb = other_dir / 'adb.exe'
            shutil.copy2(adb, other_adb)
            bundled = subprocess.Popen([str(adb)])
            other = subprocess.Popen([str(other_adb)])
            try:
                self.assertIsNone(bundled.poll())
                self.assertIsNone(other.poll())
                result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Yes'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIsNotNone(bundled.poll())
                self.assertIsNone(other.poll())
                self.assertFalse(root.exists())
            finally:
                for process in (bundled, other):
                    if process.poll() is None:
                        process.terminate()
                    process.wait()

    def test_deletes_install_including_user_data_only_with_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            root = parent / 'DLS25Editor'
            root.mkdir()
            script = root / 'uninstall.ps1'
            shutil.copy2(pathlib.Path(__file__).with_name('uninstall.ps1'), script)
            (root / 'backups').mkdir()
            (root / 'backups' / 'save').write_text('backup')
            (root / 'custom.txt').write_text('custom')
            outside = parent / 'outside.txt'
            outside.write_text('safe')
            command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Yes']
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertTrue((root / 'backups' / 'save').exists())
            (root / '.dls25-editor-install').write_text('DLS25Editor-install-v1')
            result = subprocess.run(command, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertFalse(root.exists())
            self.assertEqual(outside.read_text(), 'safe')

    def test_windows_registration_and_removal(self):
        key_path = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\DLS25Editor'
        try:
            winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path).Close()
        except FileNotFoundError:
            pass
        else:
            self.skipTest('A real installation is registered')
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            root = parent / 'DLS25Editor'
            root.mkdir()
            (root / '.dls25-editor-install').write_text('DLS25Editor-install-v1')
            script = root / 'uninstall.ps1'
            shutil.copy2(pathlib.Path(__file__).with_name('uninstall.ps1'), script)
            harness = parent / 'harness.cs'
            harness.write_text('class Harness { static void Main(string[] args) { Setup.Register(args[0]); } }')
            exe = parent / 'harness.exe'
            csc = pathlib.Path(r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe')
            subprocess.run([str(csc), '/nologo', '/main:Harness', '/reference:System.IO.Compression.FileSystem.dll',
                            '/out:' + str(exe), str(harness), str(pathlib.Path(__file__).with_name('Setup.cs'))], check=True)
            try:
                subprocess.run([str(exe), str(root)], check=True)
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                    self.assertEqual(winreg.QueryValueEx(key, 'InstallLocation')[0], str(root))
                    self.assertIn(str(script), winreg.QueryValueEx(key, 'UninstallString')[0])
                result = subprocess.run(['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Yes'], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                with self.assertRaises(FileNotFoundError):
                    winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path)
            finally:
                try:
                    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
                        own = winreg.QueryValueEx(key, 'InstallLocation')[0] == str(root)
                    if own:
                        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key_path)
                except FileNotFoundError:
                    pass


if __name__ == '__main__':
    unittest.main()
