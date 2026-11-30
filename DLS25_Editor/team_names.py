"""Edit a team name in the versioned DLS25 language archive."""
import struct
import avatar_pack


def _read(text_pak):
    data = bytearray(text_pak)
    if len(data) < 16:
        raise ValueError('Gói ngôn ngữ không hợp lệ.')
    magic, dirs, count, strings_size = struct.unpack_from('<4I', data)
    index = 16 + dirs * 20
    strings = index + count * 24
    if magic != 0x58504b01 or strings + strings_size > len(data):
        raise ValueError('Gói ngôn ngữ không được hỗ trợ.')
    matches = []
    for i in range(count):
        pos = index + 24 * i
        row = struct.unpack_from('<6I', data, pos)
        start = strings + row[0]
        end = data.find(b'\0', start, strings + strings_size)
        if start >= strings + strings_size or end < 0:
            raise ValueError('Chỉ mục gói ngôn ngữ không hợp lệ.')
        if data[start:end] == b'dlsteamnames.xlc':
            matches.append((pos, row))
    if len(matches) != 1:
        raise ValueError('Không tìm thấy bảng tên đội duy nhất.')
    pos, (_, size, offset, flag, _, compressed_size) = matches[0]
    if flag != 2 or offset + compressed_size > len(data):
        raise ValueError('Bảng tên đội không được hỗ trợ.')
    raw = avatar_pack.zstd(bytes(data[offset:offset + compressed_size]), True, size)
    if len(raw) < 152 or raw[:4] != b'FTTL' or struct.unpack_from('<I', raw, 12)[0] != 16 or struct.unpack_from('<I', raw, 20)[0] != len(raw):
        raise ValueError('Định dạng bảng tên đội không được hỗ trợ.')
    number = struct.unpack_from('<I', raw, 16)[0]
    start = 152 + struct.unpack_from('<I', raw, 24)[0]
    if start > len(raw) or (start - 152) % 2:
        raise ValueError('Bảng mã tên đội bị lỗi.')
    keys = raw[152:start].decode('utf-16le').split('\0')
    if len(keys) != number + 1 or keys[-1]:
        raise ValueError('Danh sách mã tên đội bị lỗi.')
    return data, pos, raw, keys, start, offset, compressed_size


def abbreviations(text_pak):
    _, _, raw, keys, start, _, _ = _read(text_pak)
    length = struct.unpack_from('<I', raw, 32)[0]
    values = raw[start:start + length].decode('utf-16le').split('\0')
    if length % 2 or start + length > len(raw) or len(values) != len(keys) or values[-1]:
        raise ValueError('Danh sách tên đội bị lỗi.')
    return {key.removeprefix('TXT_TEAMNAMEABBR_'): value for key, value in zip(keys, values)
            if key.startswith('TXT_TEAMNAMEABBR_')}


def rename(text_pak, team_id, name, abbreviated=False):
    if not isinstance(name, str) or not name.strip() or '\0' in name or len(name.encode('utf-16le')) > 80:
        raise ValueError('Tên đội phải có nội dung và tối đa 40 đơn vị UTF-16.')
    data, pos, raw, keys, start, offset, compressed_size = _read(text_pak)
    key = f'TXT_TEAMNAME{"ABBR" if abbreviated else "LONG"}_{team_id}'
    if keys.count(key) != 1:
        raise ValueError('Đội này không có tên chỉnh được trong game.')
    target = keys.index(key)
    result = bytearray(raw[:start]); cursor = start
    for i in range(15):
        size_at = 32 + 8 * i
        length = struct.unpack_from('<I', raw, size_at)[0]
        if length % 2 or cursor + length > len(raw):
            raise ValueError('Dữ liệu ngôn ngữ bị lỗi.')
        values = raw[cursor:cursor + length].decode('utf-16le').split('\0')
        if len(values) != len(keys) or values[-1]:
            raise ValueError('Danh sách tên đội bị lỗi.')
        values[target] = name.strip()
        block = '\0'.join(values).encode('utf-16le')
        struct.pack_into('<I', result, size_at, len(block))
        result.extend(block); cursor += length
    if cursor != len(raw):
        raise ValueError('Dữ liệu ngôn ngữ còn thừa.')
    struct.pack_into('<I', result, 20, len(result))
    packed = avatar_pack.zstd(bytes(result), level=15)
    # Keep following assets aligned when the translated table grows.
    stored = packed + bytes((compressed_size - len(packed)) % 4)
    delta = len(stored) - compressed_size
    index = 16 + struct.unpack_from('<I', data, 4)[0] * 20
    for i in range(struct.unpack_from('<I', data, 8)[0]):
        at = index + 24 * i + 8
        other_offset = struct.unpack_from('<I', data, at)[0]
        if other_offset > offset:
            struct.pack_into('<I', data, at, other_offset + delta)
    data[offset:offset + compressed_size] = stored
    struct.pack_into('<I', data, pos + 4, len(result))
    struct.pack_into('<I', data, pos + 20, len(packed))
    return bytes(data)
