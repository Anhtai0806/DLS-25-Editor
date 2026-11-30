import ctypes
import json
from pathlib import Path
import struct

MAGIC = 0x58504b01


def image_slots(blob, ids, nested=False):
    base = 104 if nested else 0
    magic, directories, count, string_size = struct.unpack_from('<4I', blob, base)
    if magic != MAGIC or directories != 1:
        raise ValueError('Định dạng gói ảnh không được hỗ trợ.')
    index = base + 36
    strings = index + count * 24
    if strings + string_size > len(blob):
        raise ValueError('Gói ảnh bị thiếu dữ liệu.')
    rows = [struct.unpack_from('<6I', blob, index + 24 * i) for i in range(count)]
    result = {}
    for i, row in enumerate(rows):
        name_offset, size, offset, flag, _, _ = row
        end = blob.find(b'\0', strings + name_offset, strings + string_size)
        if end < 0:
            raise ValueError('Tên ảnh trong gói không hợp lệ.')
        name = blob[strings + name_offset:end].decode('ascii')
        if not name.endswith('.webp') or not name[:-5].isdigit() or int(name[:-5]) not in ids:
            continue
        next_offset = rows[i + 1][2] if i + 1 < count else len(blob) - base
        capacity = next_offset - offset
        if flag or capacity < size or base + offset + capacity > len(blob):
            raise ValueError('Vùng ảnh trong gói không hợp lệ.')
        result[int(name[:-5])] = (index + 24 * i, base + offset, capacity)
    return result


def replace_existing(blob, images, nested=False, require_all=True):
    slots = image_slots(blob, set(images), nested)
    if require_all and set(slots) != set(images):
        raise ValueError('Cầu thủ chưa có ảnh WebP trong gói lớn; chưa thể tạo ảnh mới an toàn.')
    result = bytearray(blob)
    for pid, (record, start, capacity) in slots.items():
        data = images[pid]
        if len(data) > capacity:
            raise ValueError('Ảnh mới không vừa vùng ảnh hiện có.')
        struct.pack_into('<I', result, record + 4, len(data))
        result[start:start + capacity] = data + bytes(capacity - len(data))
    return bytes(result)


def zstd(data, decompress=False, expected=0, level=3):
    dll = ctypes.CDLL(str(Path(__file__).resolve().parent / 'vendor' / 'zstd' / 'libzstd.dll'))
    if decompress:
        fn = dll.ZSTD_decompress
        fn.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t)
        fn.restype = ctypes.c_size_t
        out = ctypes.create_string_buffer(expected)
        size = fn(out, expected, data, len(data))
    else:
        dll.ZSTD_compressBound.argtypes = (ctypes.c_size_t,)
        dll.ZSTD_compressBound.restype = ctypes.c_size_t
        capacity = dll.ZSTD_compressBound(len(data))
        out = ctypes.create_string_buffer(capacity)
        fn = dll.ZSTD_compress
        fn.argtypes = (ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int)
        fn.restype = ctypes.c_size_t
        size = fn(out, capacity, data, len(data), level)
    dll.ZSTD_isError.argtypes = (ctypes.c_size_t,)
    dll.ZSTD_isError.restype = ctypes.c_uint
    if dll.ZSTD_isError(size) or (decompress and size != expected):
        raise ValueError('Không giải mã hoặc nén được chỉ mục ảnh game.')
    return out.raw[:size]


def patch_pack(blob, images, nested=False, level=3):
    base = 104 if nested else 0
    magic, directories, count, string_size = struct.unpack_from('<4I', blob, base)
    if magic != MAGIC or directories != 1:
        raise ValueError('Định dạng gói ảnh không được hỗ trợ.')
    directory = struct.unpack_from('<5I', blob, base + 16)
    if directory != (0, count, 0, 0, 0):
        raise ValueError('Chỉ mục thư mục ảnh không được hỗ trợ.')
    index = base + 36
    strings = index + count * 24
    if strings + string_size > len(blob):
        raise ValueError('Gói ảnh bị thiếu dữ liệu.')
    records = []
    for i in range(count):
        record = list(struct.unpack_from('<6I', blob, index + 24 * i))
        end = blob.find(b'\0', strings + record[0], strings + string_size)
        if end < 0:
            raise ValueError('Tên ảnh trong gói không hợp lệ.')
        name = blob[strings + record[0]:end].decode('ascii')
        length = record[5] if record[3] else record[1]
        start = base + record[2]
        if start < strings + string_size or start + length > len(blob):
            raise ValueError('Vị trí ảnh trong gói không hợp lệ.')
        records.append((name, record, blob[start:start + length]))
    replaced = {str(pid) for pid in images}
    records = [(name, r, data) for name, r, data in records if name not in {f'{pid}.{ext}' for pid in replaced for ext in ('webp', 'png')}]
    if nested:
        for i, (name, r, data) in enumerate(records):
            if name == 'playerphotos.json':
                if r[3] != 2:
                    raise ValueError('Định dạng danh sách ảnh không được hỗ trợ.')
                manifest = json.loads(zstd(data, True, r[1]))
                textures = manifest['TexSet Info']['Textures']
                textures[:] = sorted(set(textures) | replaced)
                raw = json.dumps(manifest, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
                data = zstd(raw, level=level)
                r[1], r[5] = len(raw), len(data)
                records[i] = (name, r, data)
                break
        else:
            raise ValueError('Gói ảnh thiếu danh sách ảnh.')
    for pid, data in images.items():
        records.append((f'{pid}.webp', [0, len(data), 0, 0, 0, 0], data))
    records.sort(key=lambda item: item[0])
    names = bytearray()
    for name, record, _ in records:
        record[0] = len(names)
        names.extend(name.encode('ascii') + b'\0')
    names.extend(b'\0' * (-len(names) % 4))
    offset = 36 + 24 * len(records) + len(names)
    content = bytearray()
    for _, record, data in records:
        record[2] = offset + len(content)
        content.extend(data)
        content.extend(b'\0' * (-len(content) % 4))
    result = bytearray(struct.pack('<4I5I', MAGIC, 1, len(records), len(names), 0, len(records), 0, 0, 0))
    for _, record, _ in records:
        result.extend(struct.pack('<6I', *record))
    result.extend(names)
    result.extend(content)
    if not nested:
        return bytes(result)
    prefix = bytearray(blob[:base])
    if struct.unpack_from('<4I', prefix) != (MAGIC, 2, 1, 24):
        raise ValueError('Gói ảnh ngoài không được hỗ trợ.')
    struct.pack_into('<I', prefix, 60, len(result))
    return bytes(prefix + result)
