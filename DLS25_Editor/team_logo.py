"""Replace existing Android ETC2 team logo textures in the DLS25 archive."""
import struct
import sys
from io import BytesIO
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from urllib.error import URLError
from pathlib import Path
import avatar_pack


def download_image(url):
    from PIL import Image
    url = url.strip()
    if urlsplit(url).scheme.lower() not in ('http', 'https') or not urlsplit(url).hostname:
        raise ValueError('Hãy nhập URL ảnh bắt đầu bằng http:// hoặc https://.')
    try:
        request = Request(url, headers={'User-Agent': 'DLS-Editor/1.0'})
        with urlopen(request, timeout=30) as response:
            if urlsplit(response.geturl()).scheme.lower() not in ('http', 'https'):
                raise ValueError('Địa chỉ chuyển hướng không được hỗ trợ.')
            data = response.read(15 * 1024 * 1024 + 1)
    except (URLError, TimeoutError, OSError) as e:
        raise ValueError(f'Không tải được ảnh logo: {e}') from e
    if len(data) > 15 * 1024 * 1024:
        raise ValueError('Ảnh tải về vượt quá giới hạn 15 MB.')
    try:
        with Image.open(BytesIO(data)) as image:
            if image.width * image.height > 40_000_000:
                raise ValueError('Ảnh logo quá lớn.')
            image.verify()
    except (OSError, SyntaxError, Image.DecompressionBombError) as e:
        raise ValueError('URL không trả về ảnh hợp lệ. Hãy dùng liên kết trực tiếp đến ảnh.') from e
    return BytesIO(data)


def replace(fe_pak, team_id, image_path):
    try:
        import etcpak
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parent / 'vendor'))
        try:
            import etcpak
        except ImportError as e:
            raise ValueError('Thiếu thư viện etcpak để mã hóa logo.') from e
    from PIL import Image
    square = prepare_image(image_path)
    data = bytearray(fe_pak)
    entries, data_start = _entries(data)
    for suffix, width in (('.ftc', 256), ('_thumb.ftc', 64)):
        found = entries.get(f't{team_id}{suffix}', [])
        if len(found) != 1:
            raise ValueError('Đội chưa có đủ logo gốc để thay thế.')
        pos, (_, size, offset, flag, _, _) = found[0]
        if flag or offset < data_start or offset + size > len(data) or size < 20:
            raise ValueError('Định dạng logo không được hỗ trợ.')
        old = bytes(data[offset:offset + size])
        magic, uncompressed, compressed, w, h, fmt, mips = struct.unpack_from('<4sIIHHHH', old)
        if magic != b'FTC5' or w != width or h != width or fmt != 33 or mips != width.bit_length() or 20 + compressed >= len(old):
            raise ValueError('Định dạng texture logo không được hỗ trợ.')
        base = square.resize((width,width), Image.Resampling.LANCZOS); levels = []
        for i in range(mips):
            side = max(1, width >> i)
            level = base.resize((side,side), Image.Resampling.LANCZOS)
            if side < 4: level = level.resize((4,4), Image.Resampling.NEAREST)
            levels.append(etcpak.compress_etc2_rgba(level.tobytes(), level.width, level.height))
        raw = b''.join(levels)
        if len(raw) != uncompressed:
            raise ValueError('Kích thước texture logo không hợp lệ.')
        packed = avatar_pack.zstd(raw, level=9)
        # shortcut: texture dự phòng vẫn là logo cũ, thay khi hỗ trợ bộ mã hóa tương ứng.
        result = struct.pack('<4sIIHHHH',magic,len(raw),len(packed),w,h,fmt,mips) + packed + old[20 + compressed:]
        if len(result) > size:
            # PAK entries use absolute offsets; relocating avoids overwriting neighbours.
            data.extend(bytes(-len(data) % 4))
            offset = len(data)
            data.extend(result)
            struct.pack_into('<I', data, pos + 8, offset)
        else:
            data[offset:offset + size] = result + bytes(size - len(result))
        struct.pack_into('<I',data,pos + 4,len(result))
    return bytes(data)


def _entries(data):
    if len(data) < 16:
        raise ValueError('Gói logo không hợp lệ.')
    magic, dirs, count, string_size = struct.unpack_from('<4I', data)
    index = 16 + 20 * dirs; strings = index + 24 * count
    if magic != 0x58504b01 or strings + string_size > len(data):
        raise ValueError('Gói logo không được hỗ trợ.')
    entries = {}
    for i in range(count):
        pos = index + 24 * i; row = struct.unpack_from('<6I', data, pos)
        start = strings + row[0]; end = data.find(b'\0', start, strings + string_size)
        if start >= strings + string_size or end < 0:
            raise ValueError('Chỉ mục logo không hợp lệ.')
        name = bytes(data[start:end]).decode('ascii')
        entries.setdefault(name, []).append((pos, row))
    return entries, strings + string_size


def prepare_image(image_path):
    from PIL import Image, ImageOps
    with Image.open(image_path) as source:
        if source.width * source.height > 40_000_000:
            raise ValueError('Ảnh logo quá lớn.')
        image = ImageOps.exif_transpose(source).convert('RGBA')
        image = ImageOps.contain(image, (256, 256), Image.Resampling.LANCZOS)
        square = Image.new('RGBA', (256, 256))
        square.alpha_composite(image, ((256-image.width)//2, (256-image.height)//2))
    return square


def logo_textures(fe_pak):
    result = {}
    entries, data_start = _entries(fe_pak)
    for name, found in entries.items():
        if not name.startswith('t') or not name.endswith('.ftc') or not name[1:-4].isdigit():
            continue
        if len(found) != 1:
            raise ValueError('Logo đội bị trùng trong dữ liệu.')
        _, (_, size, offset, flag, _, _) = found[0]
        if flag or offset < data_start or offset + size > len(fe_pak):
            raise ValueError('Dữ liệu logo không hợp lệ.')
        result[int(name[1:-4])] = fe_pak[offset:offset + size]
    return result


def decode_texture(texture):
    from PIL import Image
    try:
        import texture2ddecoder
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parent / 'vendor'))
        try:
            import texture2ddecoder
        except ImportError as e:
            raise ValueError('Không thể giải mã ảnh logo.') from e
    if len(texture) < 20:
        raise ValueError('Ảnh logo bị thiếu dữ liệu.')
    magic, size, packed, w, h, fmt, mips = struct.unpack_from('<4sIIHHHH', texture)
    if (magic != b'FTC5' or (w, h, fmt, mips, size) != (256, 256, 33, 9, 87408)
            or packed == 0 or 20 + packed > len(texture)):
        raise ValueError('Không thể xem định dạng logo này.')
    raw = avatar_pack.zstd(texture[20:20 + packed], True, size)
    pixels = texture2ddecoder.decode_etc2a8(raw[:w * h], w, h)
    return Image.frombytes('RGBA', (w, h), pixels, 'raw', 'BGRA')
