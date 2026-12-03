import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile


class SetupTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.exe = pathlib.Path(cls.temp.name) / 'harness.exe'
        harness = cls.exe.with_suffix('.cs')
        harness.write_text('''class Harness {
            [System.STAThread]
            static int Main(string[] args) {
                try {
                    if (args[0] == "progress" || args[0] == "progress-error") {
                        int ticks = 0;
                        int uiThread = System.Threading.Thread.CurrentThread.ManagedThreadId;
                        using (var timer = new System.Windows.Forms.Timer()) {
                            timer.Interval = 20;
                            timer.Tick += (sender, e) => ticks++;
                            timer.Start();
                            Setup.RunWithProgress((report, unusedRetry) => {
                                if (System.Threading.Thread.CurrentThread.ManagedThreadId == uiThread)
                                    throw new System.Exception("Work blocks the UI thread");
                                report("Testing progress");
                                System.Threading.Thread.Sleep(300);
                                if (ticks == 0) throw new System.Exception("UI timer did not run");
                                if (args[0] == "progress-error") throw new System.Exception("expected worker failure");
                            });
                        }
                        return 0;
                    }
                    int attempts = 0;
                    System.Func<string, bool> retry = null;
                    if (args.Length > 3) retry = message => {
                        System.Console.WriteLine(message);
                        if (args[3] == "cancel" || attempts++ > 0) return false;
                        var process = System.Diagnostics.Process.GetProcessById(int.Parse(args[4]));
                        process.Kill(); process.WaitForExit();
                        return true;
                    };
                    Setup.Install(args[0], args[1], args[2], retry,
                                  message => System.Console.WriteLine("STATUS: " + message)); return 0;
                }
                catch (System.OperationCanceledException) { return 2; }
                catch (System.Exception e) { System.Console.Error.WriteLine(e); return 1; }
            }
        }''')
        subprocess.run([
            r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe',
            '/nologo', '/main:Harness', '/reference:System.IO.Compression.FileSystem.dll',
            '/out:' + str(cls.exe), str(harness),
            str(pathlib.Path(__file__).with_name('Setup.cs')),
        ], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def install(self, root, files, *args):
        archive = root.parent / 'payload.zip'
        with zipfile.ZipFile(archive, 'w') as bundle:
            for name, content in files.items():
                bundle.writestr(name, content)
        return subprocess.run([str(self.exe), str(archive), str(root),
                               str(root.parent / 'work'), *args], capture_output=True, text=True)

    def old_install(self, root):
        root.mkdir()
        (root / '.dls25-editor-install').write_text('DLS25Editor-install-v1')
        (root / 'editor.py').write_text('old editor')

    def test_fresh_install(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            result = self.install(root, {'editor.py': 'new editor'})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('STATUS: Dang giai nen', result.stdout)
            self.assertIn('STATUS: Dang cap nhat', result.stdout)
            self.assertEqual((root / 'editor.py').read_text(), 'new editor')
            self.assertEqual((root / '.dls25-editor-install').read_text(), 'DLS25Editor-install-v1')

    def test_progress_window_keeps_ui_responsive_and_propagates_errors(self):
        result = subprocess.run([str(self.exe), 'progress'], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        result = subprocess.run([str(self.exe), 'progress-error'], capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 1)
        self.assertIn('expected worker failure', result.stderr)

    def test_repackaged_setup_has_no_duplicate_entries(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            payload = parent / 'payload'
            payload.mkdir()
            (payload / 'editor.py').write_text('new editor')
            for name in ('Go_cai_dat.bat', 'uninstall.ps1'):
                (payload / name).write_text('old uninstaller')
            setup = parent / 'setup.exe'
            subprocess.run([sys.executable, str(pathlib.Path(__file__).with_name('build_setup.py')),
                            str(payload), str(setup)], check=True)
            with zipfile.ZipFile(setup) as bundle:
                self.assertEqual(len(bundle.namelist()), len(set(bundle.namelist())))
                self.assertEqual(bundle.read('uninstall.ps1'),
                                 pathlib.Path(__file__).with_name('uninstall.ps1').read_bytes())
            raw = setup.read_bytes()
            size, = struct.unpack('<q', raw[-8:])
            archive = parent / 'payload.zip'
            archive.write_bytes(raw[-8-size:-8])
            result = subprocess.run([str(self.exe), str(archive), str(parent / 'DLS25Editor'),
                                     str(parent / 'work')], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)

    def test_update_preserves_user_files_and_nested_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            self.old_install(root)
            preserved = ['backups/save', 'data/profile', 'DLS25_Editor/backups/save', 'custom.txt']
            for name in preserved:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('keep')
            files = {'editor.py': 'new editor', 'new.py': 'new module',
                     'runtime/library/data/resource': 'bundled resource',
                     'BACKUPS/save': 'replace', 'data/profile': 'replace',
                     'DLS25_Editor/backups/save': 'replace'}
            result = self.install(root, files)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((root / 'editor.py').read_text(), 'new editor')
            self.assertEqual((root / 'new.py').read_text(), 'new module')
            self.assertEqual((root / 'runtime/library/data/resource').read_text(), 'bundled resource')
            for name in preserved:
                self.assertEqual((root / name).read_text(), 'keep')

    def test_legacy_install_without_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            self.old_install(root)
            (root / '.dls25-editor-install').unlink()
            (root / 'Chay_ung_dung.bat').write_text('launcher')
            python = root / 'runtime/python/python.exe'
            python.parent.mkdir(parents=True)
            python.write_bytes(b'old runtime')
            result = self.install(root, {'editor.py': 'new editor'})
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((root / '.dls25-editor-install').exists())

    def test_unrelated_folder_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            root.mkdir()
            (root / 'editor.py').write_text('unrelated')
            result = self.install(root, {'editor.py': 'new editor'})
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((root / 'editor.py').read_text(), 'unrelated')

    def test_locked_file_leaves_old_install_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            self.old_install(root)
            locked = root / 'runtime.dll'
            locked.write_text('old runtime')
            with locked.open('rb'):
                result = self.install(root, {'editor.py': 'new editor', 'runtime.dll': 'new runtime'})
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('Retry', result.stderr)
            self.assertEqual((root / 'editor.py').read_text(), 'old editor')
            self.assertEqual(locked.read_text(), 'old runtime')

    def test_update_stops_only_its_bundled_adb(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            root = parent / 'DLS25Editor'
            self.old_install(root)
            adb = root / 'runtime/platform-tools/adb.exe'
            adb.parent.mkdir(parents=True)
            source = parent / 'sleeper.cs'
            source.write_text('class Sleeper { static void Main() { System.Threading.Thread.Sleep(120000); } }')
            subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe',
                            '/nologo', '/out:' + str(adb), str(source)], check=True)
            other_adb = parent / 'other/adb.exe'
            other_adb.parent.mkdir()
            shutil.copy2(adb, other_adb)
            bundled = subprocess.Popen([str(adb)])
            other = subprocess.Popen([str(other_adb)])
            try:
                result = self.install(root, {'editor.py': 'new editor',
                                             'runtime/platform-tools/adb.exe': 'new adb'})
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIsNotNone(bundled.poll())
                self.assertIsNone(other.poll())
                self.assertEqual(adb.read_text(), 'new adb')
            finally:
                for process in (bundled, other):
                    if process.poll() is None:
                        process.terminate()
                    process.wait()

    def test_running_python_can_be_closed_and_retried_or_update_cancelled(self):
        for action in ('retry', 'cancel'):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as tmp:
                parent = pathlib.Path(tmp)
                root = parent / 'DLS25Editor'
                self.old_install(root)
                python = root / 'runtime/python/python.exe'
                python.parent.mkdir(parents=True)
                source = parent / 'sleeper.cs'
                source.write_text('class Sleeper { static void Main() { System.Threading.Thread.Sleep(120000); } }')
                subprocess.run([r'C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe',
                                '/nologo', '/out:' + str(python), str(source)], check=True)
                old_python = python.read_bytes()
                adb = root / 'runtime/platform-tools/adb.exe'
                adb.parent.mkdir(parents=True)
                shutil.copy2(python, adb)
                process = subprocess.Popen([str(python)])
                adb_process = subprocess.Popen([str(adb)])
                try:
                    result = self.install(root, {'editor.py': 'new editor',
                                                 'runtime/python/python.exe': 'new python'},
                                          action, str(process.pid))
                    self.assertIn(str(python), result.stdout)
                    self.assertIn('Retry', result.stdout)
                    if action == 'retry':
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual((root / 'editor.py').read_text(), 'new editor')
                        self.assertEqual(python.read_text(), 'new python')
                        self.assertIsNotNone(process.poll())
                        self.assertIsNotNone(adb_process.poll())
                    else:
                        self.assertEqual(result.returncode, 2, result.stderr)
                        self.assertEqual((root / 'editor.py').read_text(), 'old editor')
                        self.assertEqual(python.read_bytes(), old_python)
                        self.assertIsNone(process.poll())
                        self.assertIsNone(adb_process.poll())
                finally:
                    for running in (process, adb_process):
                        if running.poll() is None:
                            running.terminate()
                        running.wait()

    def test_failed_copy_restores_replaced_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp) / 'DLS25Editor'
            self.old_install(root)
            (root / 'blocked').write_text('user file')
            result = self.install(root, {'editor.py': 'new editor', 'blocked/child': 'new'})
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((root / 'editor.py').read_text(), 'old editor')
            self.assertEqual((root / 'blocked').read_text(), 'user file')

    def test_invalid_archive_leaves_old_install_unchanged(self):
        with tempfile.TemporaryDirectory() as tmp:
            parent = pathlib.Path(tmp)
            root = parent / 'DLS25Editor'
            self.old_install(root)
            archive = parent / 'bad.zip'
            archive.write_bytes(b'broken')
            result = subprocess.run([str(self.exe), str(archive), str(root), str(parent / 'work')],
                                    capture_output=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual((root / 'editor.py').read_text(), 'old editor')


if __name__ == '__main__':
    unittest.main()
