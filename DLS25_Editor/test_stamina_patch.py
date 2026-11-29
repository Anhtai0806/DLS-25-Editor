import hashlib
import struct
import unittest
import zlib

import stamina_patch


class StaminaPatchTests(unittest.TestCase):
    def test_current_dex_layout(self):
        data = bytearray(0x261c0)
        data[:8] = b'dex\n035\0'
        data[0x26176:0x2617c] = bytes.fromhex('14097c920000')
        data[0x26198:0x261b8] = bytes.fromhex('d0ff9f24379f0300019f71206d01e1000c0928ef000000000000000000000000')
        patched = stamina_patch.patch_dex(data)
        self.assertEqual(patched[0x26198:0x2619c], bytes.fromhex('d0ff4c1d'))
        self.assertEqual(stamina_patch.patch_dex(patched), patched)
        data[0x2619a:0x2619c] = bytes.fromhex('f915')
        self.assertEqual(stamina_patch.patch_dex(data), patched)
        data[0x261a0] ^= 1
        with self.assertRaises(ValueError):
            stamina_patch.patch_dex(data)

    def test_patch_is_checked_and_idempotent(self):
        data = bytearray(0x19200)
        data[:8] = b'dex\n035\0'
        original = {
            0x1917a: '380f2100',
            0x19186: '3a0f1300',
            0x19190: '369f0e00',
            0x19194: '71206d01e100',
            0x1919a: '0c09',
            0x191ac: '220179001a028f0270207f0221002701220179001a02f80170207f0221002701',
        }
        for offset, value in original.items():
            value = bytes.fromhex(value)
            data[offset:offset + len(value)] = value
        patched = stamina_patch.patch_dex(data)
        self.assertEqual(patched[0x191ac:0x191b0], bytes.fromhex('d0ff4c1d'))
        self.assertEqual(patched[12:32], hashlib.sha1(patched[32:]).digest())
        self.assertEqual(struct.unpack_from('<I', patched, 8)[0], zlib.adler32(patched[12:]) & 0xffffffff)
        self.assertEqual(stamina_patch.patch_dex(patched), patched)
        old = bytearray(patched)
        old[0x191ae:0x191b0] = bytes.fromhex('9f24')
        self.assertEqual(stamina_patch.patch_dex(old), patched)
        old[0x191ae:0x191b0] = bytes.fromhex('f915')
        self.assertEqual(stamina_patch.patch_dex(old), patched)
        data[0x19194] ^= 1
        with self.assertRaises(ValueError):
            stamina_patch.patch_dex(data)


if __name__ == '__main__':
    unittest.main()
