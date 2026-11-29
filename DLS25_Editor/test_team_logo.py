import struct
from io import BytesIO
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from PIL import Image
import team_logo


def fixture():
    names = b't72.ftc\0t72_thumb.ftc\0'
    offset = 36 + 48 + len(names)
    entries = []
    contents = bytearray()
    for name_offset, width in ((0, 256), (8, 64)):
        size = 128
        entries.append((name_offset, size, offset + len(contents), 0, 0, 0))
        raw_size = 87408 if width == 256 else 5488
        header = struct.pack('<4sIIHHHH', b'FTC5', raw_size, 1, width, width, 33, width.bit_length())
        contents.extend(header + b'x' * (size - len(header)))
    header = struct.pack('<4I5I', 0x58504b01, 1, 2, len(names), 0, 2, 0, 0, 0)
    return header + b''.join(struct.pack('<6I', *r) for r in entries) + names + contents


class TeamLogoTests(unittest.TestCase):
    def test_download_validates_image_and_rejects_invalid_urls_and_content(self):
        image = BytesIO()
        Image.new('RGBA', (512, 512), 'blue').save(image, format='PNG')
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.geturl.return_value = 'https://example.com/logo.png'
        response.read.return_value = image.getvalue()
        with mock.patch.object(team_logo, 'urlopen', return_value=response) as download:
            self.assertEqual(team_logo.download_image('https://example.com/logo.png').read(), image.getvalue())
            response.read.return_value = b'<html>not an image</html>'
            with self.assertRaisesRegex(ValueError, 'ảnh hợp lệ'):
                team_logo.download_image('https://example.com/page')
            response.read.return_value = b'x' * (15 * 1024 * 1024 + 1)
            with self.assertRaisesRegex(ValueError, '15 MB'):
                team_logo.download_image('https://example.com/large')
        with mock.patch.object(team_logo, 'urlopen') as download:
            for url in ('file:///C:/logo.png', 'not a url', 'https://'):
                with self.assertRaises(ValueError): team_logo.download_image(url)
            download.assert_not_called()

    def test_oversized_logo_relocates_both_entries_and_can_be_replaced_again(self):
        original = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'logo.png'
            Image.new('RGBA', (512, 512), 'blue').save(path)
            with mock.patch.object(team_logo.avatar_pack, 'zstd', return_value=b'y' * 200):
                changed = team_logo.replace(original, 72, path)
                again = team_logo.replace(changed, 72, path)
            self.assertEqual(again, changed)
            self.assertEqual(changed[84:len(original)], original[84:])
            for i, width in enumerate((256, 64)):
                _, size, offset, flag, _, _ = struct.unpack_from('<6I', changed, 36 + 24 * i)
                self.assertGreaterEqual(offset, len(original))
                self.assertEqual(offset % 4, 0)
                self.assertEqual(flag, 0)
                texture = changed[offset:offset + size]
                self.assertEqual(struct.unpack_from('<HH', texture, 12), (width, width))
                self.assertEqual(texture[20:220], b'y' * 200)
                self.assertEqual(texture[220:], b'x' * 107)

    def test_replaces_both_textures_without_touching_input(self):
        original = fixture()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'logo.png'; Image.new('RGBA',(12,12),(0,0,255,255)).save(path)
            with mock.patch.object(team_logo.avatar_pack, 'zstd', return_value=b'y'):
                changed = team_logo.replace(original,72,path)
            self.assertNotEqual(changed, original)
            self.assertEqual(len(changed), len(original))
            self.assertIn(b'y', changed)
            with self.assertRaises(ValueError): team_logo.replace(original,73,path)


if __name__ == '__main__': unittest.main()
