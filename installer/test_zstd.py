import os
import pathlib
import subprocess
import sys
import unittest


class BundledZstdTest(unittest.TestCase):
    def test_round_trip_without_git_on_path(self):
        root = pathlib.Path(__file__).resolve().parents[1] / 'DLS25_Editor'
        env = os.environ.copy()
        env['PATH'] = str(pathlib.Path(os.environ['SystemRoot']) / 'System32')
        code = "import avatar_pack; data=b'hello team names'*100; packed=avatar_pack.zstd(data); assert avatar_pack.zstd(packed, True, len(data)) == data"
        subprocess.run([sys.executable, '-c', code], cwd=root, env=env, check=True)


if __name__ == '__main__':
    unittest.main()
