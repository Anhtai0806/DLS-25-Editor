"""Version-specific ARM64 patch for Career CPU difficulty."""
import hashlib

EXPECTED_SHA256 = '92e1edeb3993d0bcff7c67355df8cf15535f5dd2af9cbe1fdab375f3de21d24f'
HOOK = 0x55EB80
CAVE = 0x598454
ORIGINAL = bytes.fromhex('08428152')
BRANCH = bytes.fromhex('35e60014')
CODE = bytes.fromhex(
    'e8490090081d47f9080d40b9080500511f05007128010054'
    '084083526800a0728802088b09068052a822099b08014039'
    '48000034813e805208428152bd19ff17'
)


def patch_library(data):
    if data[HOOK:HOOK + 4] == BRANCH and data[CAVE:CAVE + len(CODE)] == CODE:
        return data
    if (hashlib.sha256(data).hexdigest() != EXPECTED_SHA256
            or data[HOOK:HOOK + 4] != ORIGINAL
            or data[CAVE:CAVE + len(CODE)] != bytes(len(CODE))):
        raise ValueError('Thư viện ARM64 không khớp phiên bản đã kiểm tra.')
    result = bytearray(data)
    result[HOOK:HOOK + 4] = BRANCH
    result[CAVE:CAVE + len(CODE)] = CODE
    return bytes(result)
