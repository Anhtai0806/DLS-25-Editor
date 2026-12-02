import hashlib
from pathlib import Path
import struct
import sys
import unittest
from unittest import mock
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import roster_sync_patch


class RosterSyncPatchTest(unittest.TestCase):
    def test_bundled_dex_integrity_and_idempotence(self):
        dex = roster_sync_patch.PAYLOAD.read_bytes()
        self.assertEqual(hashlib.sha256(dex).hexdigest(), roster_sync_patch.PATCHED)
        self.assertEqual(dex[12:32], hashlib.sha1(dex[32:]).digest())
        self.assertEqual(struct.unpack_from('<I', dex, 8)[0], zlib.adler32(dex[12:]) & 0xffffffff)
        self.assertEqual(roster_sync_patch.patch_dex(dex), dex)

    def test_foreign_game_and_corrupt_payload_are_rejected(self):
        with self.assertRaises(ValueError): roster_sync_patch.patch_dex(b'other version')
        original = b'checked original fixture'
        with mock.patch.object(roster_sync_patch, 'ORIGINAL', hashlib.sha256(original).hexdigest()):
            self.assertEqual(roster_sync_patch.patch_dex(original), roster_sync_patch.PAYLOAD.read_bytes())
            with mock.patch.object(Path, 'read_bytes', return_value=b'corrupt'):
                with self.assertRaises(ValueError): roster_sync_patch.patch_dex(original)
            with mock.patch.object(Path, 'read_bytes', side_effect=FileNotFoundError):
                with self.assertRaises(ValueError): roster_sync_patch.patch_dex(original)

    def test_previous_roster_guard_upgrades_to_allstar_fix(self):
        previous = b'checked previous roster guard'
        with mock.patch.object(roster_sync_patch, 'LEGACY', hashlib.sha256(previous).hexdigest()):
            self.assertEqual(roster_sync_patch.patch_dex(previous), roster_sync_patch.PAYLOAD.read_bytes())


if __name__ == '__main__':
    unittest.main()
