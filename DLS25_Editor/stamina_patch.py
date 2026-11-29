"""Version-specific offline match recovery patch for the current debug APK."""
import hashlib
import struct
import zlib


def patch_dex(data):
    dex = bytearray(data)
    previous = bytes.fromhex('d0ff9f24379f0300019f71206d01e1000c0928ef000000000000000000000000')
    prior_15 = bytes.fromhex('d0fff915379f0300019f71206d01e1000c0928ef000000000000000000000000')
    updated = bytes.fromhex('d0ff4c1d379f0300019f71206d01e1000c0928ef000000000000000000000000')
    if len(dex) > 0x261b8 and dex[0x26176:0x2617c] == bytes.fromhex('14097c920000'):
        if dex[0x26198:0x261b8] not in (previous, prior_15, updated):
            raise ValueError('Phiên bản game không khớp bản vá hồi thể lực.')
        dex[0x26198:0x261b8] = updated
        dex[12:32] = hashlib.sha1(dex[32:]).digest()
        struct.pack_into('<I', dex, 8, zlib.adler32(dex[12:]) & 0xffffffff)
        return bytes(dex)
    changes = {
        0x1917a: ('380f2100', '380f2900'),
        0x19186: ('3a0f1300', '3a0f2300'),
        0x19190: ('369f0e00', '369f1e00'),
        0x19194: ('71206d01e100', '29000c000000'),
        0x1919a: ('0c09', '0000'),
        0x191ac: ('220179001a028f0270207f0221002701220179001a02f80170207f0221002701',
                  'd0ff4c1d379f0300019f71206d01e1000c0928ef000000000000000000000000'),
    }
    if len(dex) < 0x191cc or not dex.startswith(b'dex\n'):
        raise ValueError('Tệp DEX không hợp lệ.')
    for offset, (before, after) in changes.items():
        before, after = bytes.fromhex(before), bytes.fromhex(after)
        if len(before) != len(after):
            raise AssertionError('Bản vá DEX có kích thước không hợp lệ.')
        current = dex[offset:offset + len(before)]
        old_recovery = bytes.fromhex('d0ff9f24379f0300019f71206d01e1000c0928ef000000000000000000000000')
        if current not in (before, after) and not (offset == 0x191ac and current in (old_recovery, prior_15)):
            raise ValueError('Phiên bản game không khớp bản vá hồi thể lực.')
        dex[offset:offset + len(after)] = after
    dex[12:32] = hashlib.sha1(dex[32:]).digest()
    struct.pack_into('<I', dex, 8, zlib.adler32(dex[12:]) & 0xffffffff)
    return bytes(dex)
