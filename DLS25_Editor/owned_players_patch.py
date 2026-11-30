"""Exclude owned players from every native opponent roster in the ARM64 debug game."""
import hashlib

START, END = 0x318B34, 0x319304
HOOK = 0x318BC8
ORIGINAL = bytes.fromhex('011e0054')
UPDATED = bytes.fromhex('1f2003d5')
CAVE = 0x598500
REFILL_HOOK = 0x318F10
REFILL_ORIGINAL = bytes.fromhex('d37e4093')
REFILL_BRANCH = bytes.fromhex('7cfd0914')
CODE = bytes.fromhex('80420d91812a8052c002219b04ec40b905f840b906f440b9892a6cf9eaa30c91eb174bf9020080d2100080925f0009ebe203005483420d91430c019b67f840b9270300377f0000ebe002005467ec40b9640000348702003402000014470200356d0040b90c0080d29f010beb020100548e0980d28e290e9bcf014079bf010f6b200100548c050091f8ffff17ff00046b600100541f0600b161000054f00302aaf10303aa42040091e1ffff171f0600b160030054e20310aae30311aa6d0040b9080040b98c120591ae0080528f0140b9ff01086b410000548d0100b98c110091ce05007141ffff540c0080d26e686cb80e682cb88c1100919f5105f183ffff5404ec00b905f800b906f400b9f30302aaf603022a882a6cf93f02f617d37e4093882a6cf93c02f617')
NATIONAL_HOOK = 0x318B54
NATIONAL_ORIGINAL = bytes.fromhex('803d0037')
FUNCTION_SHA256 = '2a45bea3af77903a7f0addf552ee3acd5d8cf5e7e5584bdddb0f74901702fbb7'


def patch_library(data):
    if (len(data) < CAVE + len(CODE) or data[:7] != b'\x7fELF\x02\x01\x01'
            or data[18:20] != b'\xb7\x00' or data[HOOK:HOOK+4] not in (ORIGINAL, UPDATED)
            or data[NATIONAL_HOOK:NATIONAL_HOOK+4] not in (NATIONAL_ORIGINAL, UPDATED)):
        raise ValueError('Thư viện ARM64 không khớp bản sửa cầu thủ trùng đội.')
    if data[REFILL_HOOK:REFILL_HOOK+4] not in (REFILL_ORIGINAL, REFILL_BRANCH) or data[CAVE:CAVE+len(CODE)] not in (bytes(len(CODE)), CODE):
        raise ValueError('Vùng mã thay cầu thủ không khớp phiên bản đã kiểm tra.')
    function = bytearray(data[START:END])
    function[HOOK-START:HOOK-START+4] = ORIGINAL
    function[NATIONAL_HOOK-START:NATIONAL_HOOK-START+4] = NATIONAL_ORIGINAL
    function[REFILL_HOOK-START:REFILL_HOOK-START+4] = REFILL_ORIGINAL
    if hashlib.sha256(function).hexdigest() != FUNCTION_SHA256:
        raise ValueError('Hàm tạo đội đối thủ khác phiên bản đã kiểm tra.')
    # The adapter sets ScT=0 for every owned card. Native code previously only
    # removed that player when the opponent's team ID matched ScT (Arsenal=0).
    # Search by owned PID in every team and promote an unowned reserve into its slot.
    result = bytearray(data)
    result[HOOK:HOOK+4] = UPDATED
    # National teams also play against the user; include them in the same filter.
    result[NATIONAL_HOOK:NATIONAL_HOOK+4] = UPDATED
    result[REFILL_HOOK:REFILL_HOOK+4] = REFILL_BRANCH
    result[CAVE:CAVE+len(CODE)] = CODE
    return bytes(result)


def original_library(data):
    """Normalize this checked patch for the commentary module's full-library hash."""
    if (data[HOOK:HOOK+4] == ORIGINAL and data[NATIONAL_HOOK:NATIONAL_HOOK+4] == NATIONAL_ORIGINAL
            and data[REFILL_HOOK:REFILL_HOOK+4] == REFILL_ORIGINAL
            and data[CAVE:CAVE+len(CODE)] == bytes(len(CODE))):
        return data
    patch_library(data)
    result=bytearray(data)
    result[HOOK:HOOK+4]=ORIGINAL
    result[NATIONAL_HOOK:NATIONAL_HOOK+4]=NATIONAL_ORIGINAL
    result[REFILL_HOOK:REFILL_HOOK+4]=REFILL_ORIGINAL
    result[CAVE:CAVE+len(CODE)]=bytes(len(CODE))
    return bytes(result)
