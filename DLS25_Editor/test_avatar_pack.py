import json
import struct
import unittest

import avatar_pack


def make_pack(items):
    names = bytearray()
    rows = []
    for name, raw, compressed in sorted(items):
        offset = len(names)
        names.extend(name.encode('ascii') + b'\0')
        data = avatar_pack.zstd(raw) if compressed else raw
        rows.append((offset, len(raw), data, compressed))
    names.extend(bytes(-len(names) % 4))
    data_start = 36 + 24 * len(rows) + len(names)
    out = bytearray(struct.pack('<4I5I', avatar_pack.MAGIC, 1, len(rows), len(names), 0, len(rows), 0, 0, 0))
    payload = bytearray()
    for name_offset, size, data, compressed in rows:
        out.extend(struct.pack('<6I', name_offset, size, data_start + len(payload), 2 if compressed else 0, 0, len(data) if compressed else 0))
        payload.extend(data)
        payload.extend(bytes(-len(payload) % 4))
    return bytes(out + names + payload)


def unpack(blob, base=0):
    _, _, count, string_size = struct.unpack_from('<4I', blob, base)
    index = base + 36
    strings = index + 24 * count
    result = {}
    for i in range(count):
        name_offset, size, offset, flag, _, compressed_size = struct.unpack_from('<6I', blob, index + i * 24)
        start = strings + name_offset
        name = blob[start:blob.index(b'\0', start, strings + string_size)].decode('ascii')
        length = compressed_size if flag else size
        value = blob[base + offset:base + offset + length]
        result[name] = avatar_pack.zstd(value, True, size) if flag == 2 else value
    return result


class AvatarPackTests(unittest.TestCase):
    def test_existing_replacement_keeps_other_entries_and_rejects_missing(self):
        original = make_pack([('10.webp', b'old-photo', False), ('20.webp', b'untouched', False)])
        updated = avatar_pack.replace_existing(original, {10: b'new'})
        self.assertEqual(len(updated), len(original))
        self.assertEqual(unpack(updated), {'10.webp': b'new', '20.webp': b'untouched'})
        updated = avatar_pack.replace_existing(updated, {10: b'new-photo'})
        self.assertEqual(unpack(updated)['10.webp'], b'new-photo')
        with self.assertRaises(ValueError):
            avatar_pack.replace_existing(original, {30: b'new'})

    def test_replace_and_add_images_in_both_packs(self):
        manifest = json.dumps({'TexSet Info': {'Textures': ['10'], 'Duplicates': []}}).encode()
        inner = make_pack([('10.webp', b'old', False), ('other.webp', b'keep', False), ('playerphotos.json', manifest, True)])
        prefix = bytearray(104)
        struct.pack_into('<4I', prefix, 0, avatar_pack.MAGIC, 2, 1, 24)
        struct.pack_into('<I', prefix, 60, len(inner))
        big = avatar_pack.patch_pack(bytes(prefix) + inner, {10: b'new', 20: b'added'}, nested=True)
        result = unpack(big, 104)
        self.assertEqual((result['10.webp'], result['20.webp'], result['other.webp']), (b'new', b'added', b'keep'))
        self.assertEqual(json.loads(result['playerphotos.json'])['TexSet Info']['Textures'], ['10', '20'])
        self.assertEqual(struct.unpack_from('<I', big, 60)[0], len(big) - 104)
        small = avatar_pack.patch_pack(make_pack([('10.webp', b'old', False)]), {10: b'new', 20: b'added'})
        self.assertEqual(unpack(small), {'10.webp': b'new', '20.webp': b'added'})


if __name__ == '__main__':
    unittest.main()
