import struct
import unittest
import avatar_pack
import team_names


def fixture():
    keys = 'TXT_TEAMNAMELONG_72\0TXT_TEAMNAMELONG_76\0'.encode('utf-16le')
    header = bytearray(152)
    header[:4] = b'FTTL'
    struct.pack_into('<III', header, 12, 16, 2, 0)
    struct.pack_into('<I', header, 24, len(keys))
    block = 'I Milan\0A Milan\0'.encode('utf-16le')
    for i in range(15):
        struct.pack_into('<II', header, 32 + 8 * i, len(block), i)
    raw = header + keys + block * 15
    struct.pack_into('<I', raw, 20, len(raw))
    compressed = avatar_pack.zstd(bytes(raw), level=1)
    names = b'dlsteamnames.xlc\0'
    offset = 36 + 24 + len(names)
    pak = bytearray(struct.pack('<4I5I', 0x58504b01, 1, 1, len(names), 0, 1, 0, 0, 0))
    pak.extend(struct.pack('<6I', 0, len(raw), offset, 2, 0, len(compressed)))
    pak.extend(names);pak.extend(compressed)
    return bytes(pak)


class TeamNameTests(unittest.TestCase):
    def test_long_and_short_names_preserve_other_teams(self):
        for name in ('X', 'Inter Milan Football Club'):
            pak = team_names.rename(fixture(), 72, name)
            size, offset, compressed = struct.unpack_from('<II', pak, 40)[0], struct.unpack_from('<I', pak, 44)[0], struct.unpack_from('<I', pak, 56)[0]
            raw = avatar_pack.zstd(pak[offset:offset + compressed], True, size)
            self.assertEqual(raw.count((name+'\0').encode('utf-16le')), 15)
            self.assertEqual(raw.count('A Milan\0'.encode('utf-16le')), 15)
            self.assertEqual(struct.unpack_from('<I', raw, 20)[0], len(raw))

    def test_rejects_missing_team_and_nul(self):
        with self.assertRaises(ValueError): team_names.rename(fixture(), 999, 'Example')
        with self.assertRaises(ValueError): team_names.rename(fixture(), 72, 'Bad\0Name')


if __name__ == '__main__': unittest.main()
