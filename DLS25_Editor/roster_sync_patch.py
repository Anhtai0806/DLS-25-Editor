"""Install the roster handshake only on the exact checked debug DEX."""
import hashlib
from pathlib import Path

ORIGINAL = '1a4bbb2e468e10fa1a3e3de76b3b7dc7499363d5dc2d9c29ad57bf80da309e83'
LEGACY = '2329d6122d8cae05aa5c32c89dbba233a647321cd116a34ade1743e76bf300d8'
PATCHED = '43776f8b8361d0293fc428954afd8dfa55908dc56c6e9a3cd946eb589900c5bc'
PAYLOAD = Path(__file__).resolve().parent / 'vendor' / 'roster_sync' / 'classes5.dex'


def patch_dex(data):
    digest = hashlib.sha256(data).hexdigest()
    if digest == PATCHED:
        return data
    if digest not in (ORIGINAL, LEGACY):
        raise ValueError('Mã game khác phiên bản đã kiểm tra đồng bộ đội hình; chưa ghi dữ liệu.')
    try:
        patched = PAYLOAD.read_bytes()
    except OSError as error:
        raise ValueError('Không đọc được bản vá đồng bộ đội hình; hãy cài lại Editor.') from error
    if hashlib.sha256(patched).hexdigest() != PATCHED:
        raise ValueError('Bản vá đồng bộ đội hình bị thiếu hoặc không toàn vẹn; hãy cài lại Editor.')
    return patched
