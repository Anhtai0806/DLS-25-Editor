import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import editor


class PortableAdbTest(unittest.TestCase):
    def test_uses_bundled_key_even_when_home_has_another(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            files = ['vendor/signing/debug.keystore', 'runtime/build-tools/zipalign.exe',
                     'runtime/build-tools/apksigner.bat', 'runtime/jbr/bin/java.exe',
                     'home/.android/debug.keystore']
            for name in files:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.touch()
            with mock.patch.object(editor, 'ROOT', root), mock.patch.object(editor.Path, 'home', return_value=root / 'home'):
                self.assertEqual(editor.signing_tools()[2], root / 'vendor/signing/debug.keystore')

    def test_photo_check_uses_bundled_adb_and_handles_status(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            adb = root / 'runtime' / 'platform-tools' / 'adb.exe'
            adb.parent.mkdir(parents=True)
            adb.touch()
            with mock.patch.object(editor, 'ROOT', root), mock.patch.object(editor.subprocess, 'run') as run:
                run.return_value = subprocess.CompletedProcess([], 1, b'', b'')
                self.assertTrue(editor.private_path_available('serial', 'files/1_1.webp'))
                self.assertEqual(run.call_args.args[0][0], str(adb))
                run.return_value = subprocess.CompletedProcess([], 0, b'', b'')
                self.assertFalse(editor.private_path_available('serial', 'files/1_1.webp'))
                run.return_value = subprocess.CompletedProcess([], 1, b'', b'error')
                with self.assertRaises(RuntimeError):
                    editor.private_path_available('serial', 'files/1_1.webp')

    def test_missing_key_reports_its_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            with mock.patch.object(editor, 'ROOT', root), mock.patch.object(editor.Path, 'home', return_value=root):
                with self.assertRaisesRegex(ValueError, 'debug.keystore') as error:
                    editor.signing_tools()
            self.assertIn(str(root), str(error.exception))


if __name__ == '__main__':
    unittest.main()
