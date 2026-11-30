import pathlib
import shutil
import subprocess
import tempfile
import unittest


class UninstallTest(unittest.TestCase):
    def test_preserves_user_files_and_rejects_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            script = root / 'uninstall.ps1'
            shutil.copy2(pathlib.Path(__file__).with_name('uninstall.ps1'), script)
            (root / 'runtime').mkdir()
            (root / 'runtime' / 'app.dll').write_text('app')
            (root / 'backups').mkdir()
            (root / 'backups' / 'save').write_text('backup')
            (root / 'custom.txt').write_text('custom')
            manifest = root / 'installed-files.txt'
            manifest.write_text('runtime/app.dll\n../outside\n')
            command = ['powershell.exe', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script), '-Yes']
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertTrue((root / 'runtime' / 'app.dll').exists())
            manifest.write_text('runtime/app.dll\nuninstall.ps1\ninstalled-files.txt\n')
            self.assertEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertFalse((root / 'runtime' / 'app.dll').exists())
            self.assertEqual((root / 'backups' / 'save').read_text(), 'backup')
            self.assertEqual((root / 'custom.txt').read_text(), 'custom')


if __name__ == '__main__':
    unittest.main()
