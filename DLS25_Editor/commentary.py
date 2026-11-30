"""English commentary names and version-checked ARM64 player aliases."""
import hashlib
import struct
import owned_players_patch

LIBRARY = 'lib/arm64-v8a/libDLS25.so'
BASE_HASH = 'baf106e53d988764be79dcd2b475508521634e337c9d72b8efc5bf82b5463aaf'
HOOK, CAVE = 0x72ef6c, 0x6070a4
ORIGINAL = bytes.fromhex('f50300aa')
BRANCH = bytes.fromhex('4e60fb17')
CODE = bytes.fromhex('ec031b2aed031c2a88010010094540b8090100342a3d00532b7d10539f010a6b7b019b1abf010a6b7c019c1af8ffff17f50300aaa69f0414')
TABLE = CAVE + len(CODE)
CAPACITY = 512
DEFAULT = 'Mặc định của game'


def verify(data):
    patched = data[HOOK:HOOK + 4] == BRANCH and data[CAVE:TABLE] == CODE
    clean = bytearray(owned_players_patch.original_library(data))
    if patched:
        clean[HOOK:HOOK + 4] = ORIGINAL
        clean[CAVE:TABLE + CAPACITY * 4] = bytes(len(CODE) + CAPACITY * 4)
    if hashlib.sha256(clean).hexdigest() != BASE_HASH:
        raise ValueError('Thư viện game không khớp phiên bản hỗ trợ tên bình luận.')
    return patched


def aliases(data):
    if not verify(data):
        return {}
    result = {}
    for offset in range(TABLE, TABLE + CAPACITY * 4, 4):
        pid, source = struct.unpack_from('<HH', data, offset)
        if pid == source == 0:
            return result
        if pid in result:
            raise ValueError('Dữ liệu tên bình luận bị trùng.')
        result[pid] = source
    raise ValueError('Bảng tên bình luận không có điểm kết thúc.')


def voices(data):
    verify(data)
    first, end = struct.unpack_from('<QQ', data, 0xf1b330 - 0x1000)
    if (first, end) != (0xe7c250, 0xe8b250):
        raise ValueError('Bảng giọng bình luận không khớp.')
    names = {}
    for offset in range(first - 0x1000, end - 0x1000, 16):
        _, pid = struct.unpack_from('<HH', data, offset)
        ptr = struct.unpack_from('<Q', data, offset + 8)[0]
        if pid == 65535 or not 0xbac550 <= ptr < 0xd44c10:
            continue
        finish = data.find(b'\0', ptr, min(ptr + 100, len(data)))
        if finish < 0:
            raise ValueError('Tên bình luận không hợp lệ.')
        name = data[ptr:finish].decode('ascii')
        if name:
            names.setdefault(name, pid)
    return dict(sorted(names.items()))


def patch_library(data, mappings):
    verify(data)
    if len(mappings) >= CAPACITY:
        raise ValueError('Quá nhiều cầu thủ chọn tên bình luận.')
    result = bytearray(data)
    result[HOOK:HOOK + 4] = BRANCH
    result[CAVE:TABLE] = CODE
    result[TABLE:TABLE + CAPACITY * 4] = bytes(CAPACITY * 4)
    for i, (pid, source) in enumerate(sorted(mappings.items())):
        if not 0 <= pid < 65535 or not 0 <= source < 65535 or pid == source == 0:
            raise ValueError('ID cầu thủ hoặc giọng bình luận không hợp lệ.')
        struct.pack_into('<HH', result, TABLE + i * 4, pid, source)
    return bytes(result)
