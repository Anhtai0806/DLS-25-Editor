import copy
import datetime
import hashlib
import json
import math
import os
import re
import shlex
from pathlib import Path
import shutil
import struct
import subprocess
import threading
import tempfile
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk
import zipfile
import zlib
import uuid
import unicodedata
from io import BytesIO
import avatar_pack
import commentary
import team_data
import team_names
import team_logo
import roster_sync
import roster_sync_patch
import transfers
import owned_players_patch
from countries import COUNTRIES

ROOT = Path(__file__).resolve().parent
WORK = ROOT / 'data'
PACKAGE = 'com.firsttouchgames.dr25debug'
PROFILE = 'files/droicer/offline26/profile.json'
CATALOG = 'assets/droicer/offline26/catalog26.json'
PLAYERS = 'assets/droicer/test-catalog26/players.dat'
PHOTO_BUNDLE = 'assets/droicer/bundle-index.json'
PHOTO_SMALL = 'assets/data/playerphotos.pak'
PHOTO_PRIVATE = 'files/droicer/assetpacks/PlayerPhotos/assets/playerphotos.pak'
CONFIG = 'assets/droicer/offline26/config26.json'
TEAMS = 'assets/droicer/offline26/team-catalog25.json'
NATIVE_TEAMS = 'assets/droicer/test-catalog26/teams.dat'
TEAM_LINKS = 'assets/droicer/test-catalog26/teamplayerlinks.dat'
STATS = ('Sức mạnh', 'Thể lực', 'Tốc độ', 'Tăng tốc', 'Kiểm soát', 'Chuyền', 'Sút', 'Tắc bóng', 'Phản xạ', 'Bắt bóng')
STAT_DISPLAY_ORDER = (2, 3, 1, 0, 4, 5, 6, 7, 8, 9)
NATIVE_ORDER = (3, 2, 1, 0, 7, 4, 6, 5, 8, 9)
FEET = {0:'Trái', 1:'Phải', 2:'Hai chân, ưu tiên trái', 3:'Hai chân, ưu tiên phải'}
SOCKS = {0:'Dài', 1:'Ngắn', 2:'Kiểu 2 (chưa xác minh)', 3:'Kiểu 3 (chưa xác minh)'}
BODY_TYPES = {0:'Bình thường', 1:'Gầy', 2:'Đậm / chắc'}
CARD_TYPES = {0:'Thường', 1:'Special xám', 2:'Special tím', 3:'Special xanh'}
CARD_FLAGS = {0:0, 1:0x800, 2:0x8000, 3:0x10000}
CARD_FLAG_MASK = 0x18800
HAIR_COLORS = ('Đen', 'Nâu sáng', 'Nâu đậm', 'Vàng', 'Vàng đậm', 'Hung', 'Xám', 'Vàng rất sáng', 'Xanh dương', 'Đỏ', 'Hồng', 'Xanh lá', 'Hung sáng')
BEARD_STYLES = ('Không râu', 'Ria mép', 'Râu dê', 'Râu quai hàm', 'Râu mỏ neo', 'Râu đầy', 'Râu mai', 'Râu lún phún', 'Ria mép và quai hàm', 'Ria mép và râu mai', 'Râu dê kiểu 2', 'Râu dê kiểu 3')
POSITIONS = {0:('GK · Thủ môn',0),1:('LB · Hậu vệ trái',1),2:('RB · Hậu vệ phải',1),3:('CB · Trung vệ (mã 3)',1),4:('CB · Trung vệ (mã 4)',1),5:('CB · Trung vệ',1),6:('LWB · Hậu vệ biên trái',1),7:('RWB · Hậu vệ biên phải',2),8:('DM · Tiền vệ phòng ngự',2),11:('CM · Tiền vệ trung tâm',2),16:('RM · Tiền vệ phải',2),17:('LM · Tiền vệ trái',2),18:('AM · Tiền vệ tấn công',2),19:('CF · Tiền đạo cắm',3),20:('LW · Tiền đạo cánh trái',3),21:('RW · Tiền đạo cánh phải',3),22:('SS · Hộ công',3)}


def adb_executable():
    bundled = ROOT / 'runtime' / 'platform-tools' / 'adb.exe'
    return str(bundled) if bundled.exists() else 'adb'


def parse_integer(value, field):
    text = str(value).strip()
    if not text:
        raise ValueError(f'{field}: đang để trống. Hãy nhập số nguyên hoặc chọn một giá trị trong danh sách.')
    try:
        return int(text)
    except ValueError:
        raise ValueError(f'{field}: giá trị {text!r} không hợp lệ. Hãy nhập số nguyên (ví dụ: 0, 100), không dùng chữ hoặc số thập phân.') from None


def error_message(error):
    detail = str(error).strip()
    if isinstance(error, ValueError) and 'invalid literal for int() with base 10:' in detail:
        return ('Có giá trị cần là số nguyên nhưng đang để trống hoặc chứa ký tự không hợp lệ. '
                'Hãy kiểm tra các ô nhập số và ô chọn trước khi thử lại.\n\nChi tiết kỹ thuật: ' + detail)
    return detail or f'Thao tác thất bại ({type(error).__name__}).'


def command(args, data=None):
    if args[0] == 'adb':
        args = [adb_executable(), *args[1:]]
    try:
        p = subprocess.run(args, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except FileNotFoundError as e:
        raise RuntimeError(f'Không tìm thấy chương trình cần chạy: {args[0]}') from e
    if p.returncode:
        detail = '\n'.join(part.decode('utf-8', errors='replace').strip() for part in (p.stderr, p.stdout) if part.strip())
        raise RuntimeError(f'Không chạy được {Path(args[0]).name} (mã lỗi {p.returncode}).\n'
                           f'Chi tiết kỹ thuật: {detail or "Chương trình không trả về thông tin lỗi."}')
    return p.stdout


def device():
    lines = command(['adb', 'devices']).decode().splitlines()[1:]
    ids = [line.split()[0] for line in lines if line.strip().endswith('\tdevice')]
    if len(ids) != 1:
        raise ValueError('Cần kết nối đúng một điện thoại và cho phép gỡ lỗi USB.')
    return ids[0]


def adb(serial, *args, data=None):
    return command(['adb', '-s', serial, *args], data)


def read_private(serial, name):
    return adb(serial, 'exec-out', 'run-as', PACKAGE, 'cat', name)


def private_path_available(serial, path):
    executable = adb_executable()
    # Android may provide test only as a shell builtin, not a run-as executable.
    quoted_path = shlex.quote(path)
    probe = f'test -e {quoted_path} || test -L {quoted_path}'
    remote = f'run-as {shlex.quote(PACKAGE)} sh -c {shlex.quote(probe)}'
    try:
        result = subprocess.run([executable, '-s', serial, 'shell', remote], stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except FileNotFoundError as e:
        raise RuntimeError(f'Không tìm thấy chương trình ADB: {executable}') from e
    if result.returncode not in (0, 1) or result.stderr.strip() or result.stdout.strip():
        detail = '\n'.join(part.decode('utf-8', errors='replace').strip() for part in (result.stderr, result.stdout) if part.strip())
        raise RuntimeError(
            f'Không kiểm tra được tệp ảnh trên điện thoại.\nTệp: {path}\nỨng dụng game: {PACKAGE}\n'
            'Hãy kiểm tra kết nối USB, quyền gỡ lỗi USB và dùng đúng bản game debug tương thích, rồi kết nối lại trong Editor. '
            'Nếu vẫn lỗi, hãy gửi toàn bộ thông báo này để kiểm tra lệnh trên điện thoại.\n\n'
            f'Chi tiết kỹ thuật (ADB, mã lỗi {result.returncode}):\n{detail or "ADB không trả về thông tin lỗi."}')
    return result.returncode == 1


def write_private(serial, name, data):
    if name not in (PROFILE, 'files/players.dat', 'files/teams.dat', 'files/teamplayerlinks.dat', PHOTO_PRIVATE, 'files/headshotcache.dat') and not re.fullmatch(r'files/[0-9]{1,5}_[1-9][0-9]{0,9}\.webp', name):
        raise ValueError('Đường dẫn không được hỗ trợ.')
    tmp = name + '.editor_tmp'
    remote = '/data/local/tmp/dls25_editor_' + uuid.uuid4().hex
    WORK.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=WORK, delete=False) as f:
        f.write(data)
        local = Path(f.name)
    try:
        adb(serial, 'push', str(local), remote)
        adb(serial, 'shell', 'run-as', PACKAGE, 'cp', remote, tmp)
        adb(serial, 'shell', 'run-as', PACKAGE, 'chmod', '600', tmp)
        adb(serial, 'shell', 'run-as', PACKAGE, 'mv', tmp, name)
    finally:
        local.unlink(missing_ok=True)
        try: adb(serial, 'shell', 'rm', '-f', remote)
        except Exception: pass
    if read_private(serial, name) != data:
        raise RuntimeError('Kiểm tra dữ liệu sau khi ghi thất bại.')


def parse_table(blob):
    raw = bytearray(zlib.decompress(blob))
    if len(raw) < 12:
        raise ValueError('Dữ liệu cầu thủ bị thiếu.')
    version, kind, count = struct.unpack_from('<III', raw)
    if version != 134300 or kind != 10 or len(raw) != 12 + count * 200:
        raise ValueError('Định dạng players.dat không được hỗ trợ.')
    offsets = {}
    for i in range(count):
        off = 12 + i * 200
        pid = struct.unpack_from('<H', raw, off + 112)[0]
        if pid in offsets:
            raise ValueError('ID cầu thủ trùng trong dữ liệu gốc.')
        offsets[pid] = off
    return raw, offsets


def read_name(raw, off, length):
    chars = struct.unpack_from('<' + 'H' * (length // 2), raw, off)
    end = next((i for i, c in enumerate(chars) if c == 0), len(chars))
    return raw[off:off + end * 2].decode('utf-16le')


def set_name(raw, off, size, value, allow_empty=False):
    if '\0' in value:
        raise ValueError('Tên không hợp lệ.')
    encoded = value.encode('utf-16le')
    if (not allow_empty and not value.strip()) or len(encoded) > size - 2:
        raise ValueError(f'Tên phải có nội dung và tối đa {size // 2 - 1} ký tự UTF-16.')
    raw[off:off + size] = encoded + bytes(size - len(encoded))


def calculate_rating(stats, position_group, catalog):
    if len(stats) != 10 or any(not 0 <= value <= 1000 for value in stats):
        raise ValueError('Cần 10 chỉ số từ 0 đến 1000 để tính OVR.')
    weights = catalog['rating_weights'][0 if position_group == 0 else 1]
    if len(weights) != 10:
        raise ValueError('Bộ trọng số OVR trong catalog không hợp lệ.')
    total = catalog['rating_bias'] + sum(value * weight for value, weight in zip(stats, weights))
    return max(0, min(9999, total // 10000))


def body_type(flags):
    return 2 if flags & 0x20 else 1 if flags & 0x10 else 0


def search_text(value):
    normalized = unicodedata.normalize('NFD', value.casefold().replace('đ', 'd'))
    return ''.join(char for char in normalized if not unicodedata.combining(char))


def prepare_avatar(path, max_bytes=None):
    from PIL import Image, ImageOps
    with Image.open(path) as image:
        if image.width * image.height > 40_000_000:
            raise ValueError('Ảnh đại diện quá lớn.')
        image = ImageOps.fit(ImageOps.exif_transpose(image).convert('RGBA'), (256, 256), Image.Resampling.LANCZOS)
        for quality in (90, 80, 70, 60, 50, 40, 30, 20, 10, 0):
            output = BytesIO()
            image.save(output, format='WEBP', quality=quality)
            data = output.getvalue()
            if max_bytes is None or len(data) <= max_bytes:
                return data
        raise ValueError('Ảnh quá phức tạp để vừa vùng ảnh cũ. Hãy chọn ảnh đơn giản hơn hoặc ít trong suốt hơn.')


def photo_override_plan(config, pids, available):
    updated = copy.deepcopy(config)
    settings = updated['Common']['PlayerPhotos']
    if not settings.get('Enabled'):
        raise ValueError('Ảnh cầu thủ đang bị tắt trong cấu hình game.')
    overrides = settings.setdefault('PhotoOverrides', [])
    if not isinstance(overrides, list):
        raise ValueError('Danh sách ảnh thay thế không hợp lệ.')
    seen = set()
    for item in overrides:
        if not isinstance(item, dict) or type(item.get('ID')) is not int or type(item.get('Version')) is not int or item['ID'] in seen:
            raise ValueError('Danh sách ảnh thay thế bị lỗi hoặc trùng ID.')
        seen.add(item['ID'])
    paths = {}
    for pid in sorted(pids):
        if type(pid) is not int or not 0 <= pid < 65535 or pid in settings.get('DisabledPlayers', []):
            raise ValueError('Cầu thủ không hỗ trợ ảnh thay thế.')
        existing = next((item for item in overrides if item['ID'] == pid), None)
        version = max(1, existing['Version'] + 1 if existing else 1)
        for _ in range(100):
            if version > 2147483647:
                break
            path = f'files/{pid}_{version}.webp'
            if available(path):
                break
            version += 1
        else:
            raise ValueError('Không tìm được đường dẫn ảnh trống.')
        if version > 2147483647:
            raise ValueError('Phiên bản ảnh vượt giới hạn game.')
        if existing:
            existing['Version'] = version
        else:
            overrides.append({'ID': pid, 'Version': version})
        paths[pid] = path
    return updated, paths


def set_card_type(item, table, off, card_type, year):
    old_type = struct.unpack_from('<H', table, off + 186)[0]
    old_year = struct.unpack_from('<H', table, off + 174)[0]
    if card_type == old_type and year == old_year:
        return
    if card_type not in CARD_TYPES:
        raise ValueError('Kiểu thẻ này chỉ được giữ nguyên, không thể chỉnh năm.')
    if card_type and not 1900 <= year <= 2100:
        raise ValueError('Năm thẻ Special cần từ 1900 đến 2100.')
    if not card_type and year:
        raise ValueError('Thẻ thường không dùng năm; hãy xóa năm.')
    if item.get('special_type', 0) != old_type:
        raise ValueError('Loại thẻ trong catalog và dữ liệu game không khớp.')
    flags = struct.unpack_from('<I', table, off + 176)[0]
    struct.pack_into('<I', table, off + 176, (flags & ~CARD_FLAG_MASK) | CARD_FLAGS[card_type])
    struct.pack_into('<H', table, off + 174, year)
    struct.pack_into('<H', table, off + 186, card_type)
    item['special_type'] = card_type
    if isinstance(item.get('custom_player'), dict):
        item['custom_player']['edition_year'] = year
        item['custom_player']['native25_card_flag'] = CARD_FLAGS[card_type]
        item['custom_player']['native25_card_style'] = {0:'normal',1:'classic',2:'season_special',3:'modern_classic'}[card_type]
        item['custom_player']['card'] = CARD_TYPES[card_type]


def apply_player(result, cat, table, offsets, pid, values):
    if pid not in offsets or str(pid) not in cat['players']:
        raise ValueError('Không tìm thấy cầu thủ trong danh mục.')
    matches = [p for p in result['Prf']['PrPs']['PrPl'] if p['PID'] == pid and 1 in p['PPt']]
    owned = pid in result['Prf']['DrT']['Man']['LU']
    if len(matches) != (1 if owned else 0):
        raise ValueError('Không xác định được duy nhất hồ sơ cầu thủ.')
    item = cat['players'][str(pid)]
    player = matches[0] if owned else copy.deepcopy(item['profile'])
    off = offsets[pid]
    first, last = values['first'].strip(), values['last'].strip()
    if first != read_name(table, off, 32):
        set_name(table, off, 32, first)
    if last != read_name(table, off + 32, 48):
        set_name(table, off + 32, 48, last)
    nickname = values['nickname'].strip()
    if nickname != read_name(table, off + 80, 32):
        set_name(table, off + 80, 32, nickname, allow_empty=True)
    country = parse_integer(values['country'].split(' - ', 1)[0], 'Quốc gia'); height = parse_integer(values['height'], 'Chiều cao (cm)')
    if not 0 <= country <= 255 or not 120 <= height <= 230:
        raise ValueError('Mã quốc gia phải từ 0–255 và chiều cao từ 120–230 cm.')
    struct.pack_into('<H', table, off + 116, country)
    struct.pack_into('<H', table, off + 142, height)
    foot = parse_integer(values['foot'].split(' - ', 1)[0], 'Chân thuận')
    if foot not in FEET:
        raise ValueError('Chân thuận không hợp lệ.')
    table[off + 151] = foot
    item['foot'] = foot
    socks = parse_integer(values['socks'].split(' - ', 1)[0], 'Kiểu tất')
    if socks not in SOCKS:
        raise ValueError('Kiểu tất không hợp lệ.')
    table[off + 173] = (table[off + 173] & 0xfc) | socks
    body = parse_integer(values['body'].split(' - ', 1)[0], 'Thân hình')
    if body not in BODY_TYPES:
        raise ValueError('Kiểu thân hình không hợp lệ.')
    flags = struct.unpack_from('<I', table, off + 176)[0]
    if body != body_type(flags):
        struct.pack_into('<I', table, off + 176, (flags & ~0x30) | (0, 0x10, 0x20)[body])
    if values['avatar']:
        table[off + 176] |= 0x40
    if 'card_type' in values:
        card_type = parse_integer(values['card_type'].split(' - ', 1)[0], 'Kiểu thẻ')
        year_text = values['card_year'].strip()
        year = parse_integer(year_text, 'Năm thẻ Special') if year_text else 0
        set_card_type(item, table, off, card_type, year)
    face = parse_integer(values['face'].split(' - ', 1)[0], 'Khuôn mặt')
    old_face = struct.unpack_from('<H', table, off + 122)[0]
    if face != old_face:
        if not 0 <= face <= 12:
            raise ValueError('Mã khuôn mặt cần từ 0 đến 12.')
        struct.pack_into('<H', table, off + 122, face)
    hair = parse_integer(values['hair'].split(' - ', 1)[0], 'Kiểu tóc')
    old_hair = struct.unpack_from('<H', table, off + 118)[0]
    if hair != old_hair:
        if not 0 <= hair <= 31:
            raise ValueError('Mã kiểu tóc cần từ 0 đến 31.')
        struct.pack_into('<H', table, off + 118, hair)
    hair_color = parse_integer(values['hair_color'].split(' - ', 1)[0], 'Màu tóc')
    old_color = struct.unpack_from('<H', table, off + 120)[0]
    if hair_color != old_color:
        if not 0 <= hair_color < len(HAIR_COLORS):
            raise ValueError('Mã màu tóc không hợp lệ.')
        struct.pack_into('<H', table, off + 120, hair_color)
    beard = parse_integer(values['beard'].split(' - ', 1)[0], 'Kiểu râu')
    if beard != table[off + 125]:
        if not 0 <= beard < len(BEARD_STYLES):
            raise ValueError('Mã kiểu râu không hợp lệ.')
        table[off + 125] = beard
    position = parse_integer(values['position'].split(' - ', 1)[0], 'Vị trí')
    if position not in POSITIONS and position != table[off + 146]:
        raise ValueError('Vị trí cầu thủ không hợp lệ.')
    position_group = POSITIONS[position][1] if position in POSITIONS else item['position_group']
    if position != table[off + 146]:
        table[off + 146] = table[off + 147] = position
    base_changed = position_group != item['position_group']
    item['position'] = position
    item['position_group'] = position_group
    item['profile']['PGP'] = player['PGP'] = position_group
    base = [parse_integer(x, f'Chỉ số gốc - {STATS[i]}') for i, x in enumerate(values['base'])]
    current = [parse_integer(x, f'Chỉ số hiện tại - {STATS[i]}') for i, x in enumerate(values['current'])]
    boost = [parse_integer(x, f'FSt - {STATS[i]}') for i, x in enumerate(values['boost'])]
    if not all(0 <= x <= 1000 for x in base + current) or not all(-1000 <= x <= 1000 for x in boost):
        raise ValueError('Chỉ số gốc/hiện tại cần từ 0–1000; FSt từ -1000 đến 1000.')
    base_changed = base_changed or base != item['profile']['PSt']
    base_rating = calculate_rating(base, player['PGP'], cat) if owned or base_changed else item['profile']['IRa']
    for i, index in enumerate(NATIVE_ORDER):
        if base[index] != item['profile']['PSt'][index]:
            struct.pack_into('<H', table, off + 152 + i * 2, base[index])
    # IRa is the starting rating used by the coaching ceiling; PSt carries upgrades.
    player['PSt'], player['FSt'], player['IRa'] = current, boost, base_rating
    item['name'] = first + ' ' + last
    item['profile']['PSt'] = base
    if owned or base_changed:
        item['rating'] = base_rating // 100
    item['profile']['IRa'] = base_rating
    if not owned and base_changed:
        for entry in result['Prf']['PrPs']['PrPl']:
            if entry['PID'] == pid and entry.get('PPt') == [4]:
                entry['PSt'], entry['IRa'], entry['PGP'] = base[:], base_rating, position_group


def prepare_batch(profile, catalog, raw, offsets, edits):
    result, cat, table = copy.deepcopy(profile), copy.deepcopy(catalog), bytearray(raw)
    for pid, values in edits.items():
        try:
            apply_player(result, cat, table, offsets, pid, values)
        except ValueError as e:
            name = catalog['players'].get(str(pid), {}).get('name', 'Không rõ tên')
            raise ValueError(f'Cầu thủ {name} (ID {pid}):\n{error_message(e)}') from e
    roster_sync.synchronize(result, profile['Prf']['DrT']['Man'])
    return result, cat, zlib.compress(table, 9)


def prepare(profile, catalog, raw, offsets, pid, values):
    return prepare_batch(profile, catalog, raw, offsets, {pid: values})


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def ensure_apk(serial):
    WORK.mkdir(parents=True, exist_ok=True)
    apk = WORK / 'installed.apk'
    remote = adb(serial, 'shell', 'pm', 'path', PACKAGE).decode().strip()
    if not remote.startswith('package:') or '\n' in remote:
        raise ValueError('Không tìm thấy APK debug đơn trên điện thoại.')
    remote = remote[8:]
    remote_hash = adb(serial, 'shell', 'sha256sum', remote).decode().split()[0]
    if not apk.exists() or sha(apk) != remote_hash:
        adb(serial, 'pull', remote, str(apk))
        if sha(apk) != remote_hash:
            raise RuntimeError('APK sao chép không khớp trên điện thoại.')
    return apk


def signing_tools():
    runtime = ROOT / 'runtime'
    sdk = runtime / 'build-tools' if runtime.exists() else Path(os.environ.get('LOCALAPPDATA', '')) / 'Android/Sdk/build-tools/36.0.0'
    align = sdk / 'zipalign.exe'; signer = sdk / 'apksigner.bat'
    bundled_key = ROOT / 'vendor' / 'signing' / 'debug.keystore'
    key = bundled_key if bundled_key.is_file() else Path.home() / '.android/debug.keystore'
    java = runtime / 'jbr' if runtime.exists() else Path('C:/Program Files/Android/Android Studio/jbr')
    if not key.is_file():
        raise ValueError(f'Không tìm thấy khóa ký: {key}\nHãy chép debug.keystore đã dùng để ký game từ máy cũ sang đường dẫn trên. Không tạo khóa mới vì sẽ không cập nhật được game hiện tại.')
    for tool in (align, signer, java / 'bin' / 'java.exe'):
        if not tool.is_file():
            raise ValueError(f'Không tìm thấy công cụ cần thiết: {tool}. Hãy cài lại DLS25 Editor.')
    return align, signer, key, java


def rebuild(apk, catalog, players, images=None, native_library=None, extra_assets=None):
    align, signer, key, java = signing_tools()
    unsigned, signed = WORK / 'unsigned.apk', WORK / 'updated.apk'
    replacements = {CATALOG: json.dumps(catalog, ensure_ascii=False, separators=(',', ':')).encode(), PLAYERS: players}
    if native_library is not None:
        replacements[commentary.LIBRARY] = native_library
    if extra_assets:
        if set(extra_assets) & set(replacements):
            raise ValueError('Tài nguyên cần cập nhật bị trùng.')
        replacements.update(extra_assets)
    with zipfile.ZipFile(apk) as source, zipfile.ZipFile(unsigned, 'w', allowZip64=True) as dest:
        if images:
            bundle = json.loads(source.read(PHOTO_BUNDLE))
            matches = [entry for entry in bundle['packs'] if entry['identifier'] == 'PlayerPhotos']
            if len(matches) != 1:
                raise ValueError('Không xác định được gói avatar trong APK.')
            entry = matches[0]
            asset = 'assets/' + entry['asset']
            big = avatar_pack.replace_existing(source.read(asset), images, nested=True)
            small = avatar_pack.replace_existing(source.read(PHOTO_SMALL), images, require_all=False)
            entry['bytes'], entry['sha256'] = len(big), hashlib.sha256(big).hexdigest()
            replacements.update({asset: big, PHOTO_SMALL: small, PHOTO_BUNDLE: json.dumps(bundle, ensure_ascii=False, separators=(',', ':')).encode()})
        seen = set()
        for info in source.infolist():
            if info.filename.startswith('META-INF/') and info.filename.upper().endswith(('.RSA', '.DSA', '.EC', '.SF', 'MANIFEST.MF')):
                continue
            data = replacements.get(info.filename)
            if data is None:
                data = source.read(info.filename)
            else:
                seen.add(info.filename)
            dest.writestr(info, data)
        if seen != set(replacements):
            raise ValueError('APK thiếu dữ liệu cầu thủ cần cập nhật.')
    command([str(align), '-f', '-p', '4', str(unsigned), str(signed)])
    env = os.environ.copy(); env['JAVA_HOME'] = str(java)
    try:
        p = subprocess.run([str(signer), 'sign', '--ks', str(key), '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android', '--key-pass', 'pass:android', str(signed)], env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
    except FileNotFoundError as e:
        raise RuntimeError(f'Không thể chạy công cụ ký APK: {signer}') from e
    if p.returncode:
        raise RuntimeError(p.stderr.decode(errors='replace'))
    return signed


class App(tk.Tk):
    def __init__(self):
        super().__init__(); self.title('DLS25 Debug · Sửa cầu thủ')
        self.geometry(f'{min(1700,self.winfo_screenwidth()-40)}x{min(900,self.winfo_screenheight()-80)}'); self.minsize(1200, 650)
        self.serial = None; self.profile = None; self.catalog = None; self.raw = None; self.offsets = None; self.ids = []; self.all_ids = []; self.team_catalog = {}; self.team_abbreviations = {}; self.native_teams = {}; self.vars = {}; self.busy = False
        self.drafts = {}; self.team_drafts = {}; self.draft_team_blob = None; self.draft_links_blob = None; self.current_pid = None; self.original_form = None; self.loading_form = False; self.edit_widgets = []
        self.transfer_drafts=[];self.loaded_profile=None;self.loaded_catalog=None;self.config=None
        self.commentary_voices = {}; self.commentary_aliases = {}; self.native_library = None
        self.photo_pack = None; self.photo_overrides = {}; self.preview_image = None; self.preview_photo_key = None
        self.team_logo_textures={};self.team_logo_image=None
        self.protocol('WM_DELETE_WINDOW', self.close)
        header = ttk.Frame(self, padding=12); header.pack(fill='x')
        ttk.Label(header, text='DLS25 DEBUG  /  SỬA CẦU THỦ', font=('Segoe UI', 17, 'bold')).pack(side='left')
        self.connect = ttk.Button(header, text='Kết nối điện thoại', command=self.connect_device); self.connect.pack(side='right')
        self.spinner = tk.Canvas(header, width=24, height=24, highlightthickness=0, background=self.cget('background'))
        self.spinner_job = None; self.spinner_step = 0
        ttk.Label(self, text='Chỉ chỉnh bản DLS25 Debug. Chỉ số thô: 590 tương ứng khoảng 59 trên thẻ.', padding=(12,0)).pack(anchor='w')
        self.status = tk.StringVar(value='Kết nối điện thoại qua USB và bật gỡ lỗi USB.'); ttk.Label(self,textvariable=self.status,padding=12).pack(side='bottom',fill='x')
        body = ttk.Frame(self, padding=12); body.pack(fill='both', expand=True)
        left = ttk.Frame(body); left.pack(side='left', fill='y', padx=(0,15))
        self.tabs=ttk.Notebook(left);self.tabs.pack(fill='both',expand=True)
        squad=ttk.Frame(self.tabs);all_players=ttk.Frame(self.tabs);teams_tab=ttk.Frame(self.tabs);transfers_tab=ttk.Frame(self.tabs)
        self.tabs.add(squad,text='Trong đội');self.tabs.add(all_players,text='Tất cả cầu thủ');self.tabs.add(teams_tab,text='Đội bóng')
        self.tabs.add(transfers_tab,text='Chuyển nhượng')
        ttk.Label(transfers_tab,text='Chuyển cầu thủ giữa các CLB hoặc vào/ra Đội của tôi.\n\nLưu các lượt chuyển thành nháp, rồi bấm Sao lưu và áp dụng tất cả.',wraplength=265,padding=10).pack(fill='x')
        export_tab=ttk.Frame(self.tabs,padding=12);self.tabs.add(export_tab,text='Xuất APK')
        ttk.Label(export_tab,text='Xuất toàn bộ game và đội hình',font=('Segoe UI',12,'bold'),wraplength=320).pack(anchor='w',pady=(0,12))
        ttk.Label(export_tab,text='Tạo một tệp APK từ game trên điện thoại đang kết nối, kèm cầu thủ sở hữu, chỉ số đã luyện, đội hình, tiền, tiến trình Career và ảnh tùy chỉnh.\n\nHãy về menu chính trong game và áp dụng hết thay đổi nháp trước khi xuất. Game sẽ tạm đóng để đọc dữ liệu, rồi mở lại.\n\nGửi APK cho máy khác và cài mới để nhận bản game cùng hồ sơ này. Cài đè lên máy đã có game sẽ giữ hồ sơ cũ của máy đó.',wraplength=320,justify='left').pack(anchor='w')
        export_button=ttk.Button(export_tab,text='Xuất game và đội hình…',command=self.export_game);export_button.pack(anchor='w',pady=16);self.edit_widgets.append((export_button,'normal'))
        self.search = tk.StringVar(); self.search.trace_add('write', lambda *_:self.fill_list()); search_entry=ttk.Entry(squad, textvariable=self.search, width=32); search_entry.pack(fill='x', pady=5); self.edit_widgets.append((search_entry,'normal'))
        self.lst = tk.Listbox(squad, width=38, font=('Segoe UI', 10), exportselection=False); self.lst.pack(fill='both', expand=True); self.lst.bind('<<ListboxSelect>>', self.selected)
        self.edit_widgets.append((self.lst,'normal'))
        self.all_search=tk.StringVar();self.all_search.trace_add('write',lambda *_:self.fill_all_list())
        all_entry=ttk.Entry(all_players,textvariable=self.all_search,width=38);all_entry.pack(fill='x',pady=5);self.edit_widgets.append((all_entry,'normal'))
        self.all_list=tk.Listbox(all_players,width=38,font=('Segoe UI',10),exportselection=False)
        all_scroll=ttk.Scrollbar(all_players,orient='vertical',command=self.all_list.yview);all_scroll.pack(side='right',fill='y')
        self.all_list.pack(side='left',fill='both',expand=True);self.all_list.config(yscrollcommand=all_scroll.set)
        self.all_list.bind('<<ListboxSelect>>',self.selected_all);self.edit_widgets.append((self.all_list,'normal'))
        self.team_search=tk.StringVar();self.team_search.trace_add('write',lambda *_:self.fill_teams())
        team_entry=ttk.Entry(teams_tab,textvariable=self.team_search,width=38);team_entry.pack(fill='x',pady=5);self.edit_widgets.append((team_entry,'normal'))
        ttk.Label(teams_tab,text='Chọn đội theo tên hoặc mã').pack(anchor='w')
        self.team_list=tk.Listbox(teams_tab,width=38,height=9,exportselection=False)
        self.team_list.pack(fill='both',expand=True);self.team_list.bind('<<ListboxSelect>>',self.selected_team);self.edit_widgets.append((self.team_list,'normal'))
        self.team_info=tk.StringVar(value='Chọn một đội')
        self.team_ids=[];self.team_player_ids=[]
        self.pending_label=tk.StringVar(value='0 cầu thủ chờ áp dụng');ttk.Label(left,textvariable=self.pending_label).pack(anchor='w',pady=(6,0))
        content_panel = ttk.Frame(body); content_panel.pack(side='left', fill='both', expand=True)
        self.build_transfer_view(content_panel)
        self.tabs.bind('<<NotebookTabChanged>>',self.transfer_tab_changed)
        self.team_view=ttk.Frame(content_panel,padding=12)
        team_controls=ttk.Frame(self.team_view);team_controls.pack(side='left',fill='y')
        self.team_title=ttk.Label(team_controls,text='Chọn một đội',font=('Segoe UI',18,'bold'),wraplength=280);self.team_title.pack(anchor='w')
        team_identity=ttk.Frame(team_controls);team_identity.pack(anchor='w',pady=(8,4))
        self.team_logo_canvas=tk.Canvas(team_identity,width=100,height=100,bg='#dddddd',highlightthickness=0);self.team_logo_canvas.pack(side='left',padx=(0,8))
        self.team_details=tk.StringVar(value='');ttk.Label(team_identity,textvariable=self.team_details,font=('Segoe UI',10),wraplength=165).pack(side='left')
        self.team_logo_status=tk.StringVar(value='Chọn đội để xem logo')
        ttk.Label(team_controls,textvariable=self.team_logo_status,wraplength=280).pack(anchor='w',pady=(0,10))
        team_actions=ttk.Frame(team_controls);team_actions.pack(anchor='w',pady=(0,20))
        logo_button=ttk.Button(team_actions,text='Sửa logo',command=self.change_team_logo);logo_button.grid(row=0,column=0,sticky='ew',padx=2,pady=3);self.edit_widgets.append((logo_button,'normal'))
        logo_url_button=ttk.Button(team_actions,text='Logo từ URL',command=lambda:self.change_team_logo(from_url=True));logo_url_button.grid(row=0,column=1,sticky='ew',padx=2,pady=3);self.edit_widgets.append((logo_url_button,'normal'))
        name_button=ttk.Button(team_actions,text='Sửa tên',command=self.rename_team);name_button.grid(row=1,column=0,sticky='ew',padx=2,pady=3);self.edit_widgets.append((name_button,'normal'))
        lineup_button=ttk.Button(team_actions,text='Sửa đội hình',command=self.show_team_lineup);lineup_button.grid(row=1,column=1,sticky='ew',padx=2,pady=3);self.edit_widgets.append((lineup_button,'normal'))
        ttk.Label(team_controls,text='Sơ đồ đội bóng',font=('Segoe UI',12,'bold')).pack(anchor='w')
        self.team_formation=tk.StringVar(value='3 - 4-2-3-1')
        self.formation_picker=ttk.Combobox(team_controls,textvariable=self.team_formation,state='readonly',width=28);self.formation_picker.pack(anchor='w',pady=(6,8));self.edit_widgets.append((self.formation_picker,'readonly'))
        self.formation_picker.bind('<MouseWheel>', lambda event: 'break')
        formation_button=ttk.Button(team_controls,text='Lưu nháp sơ đồ',command=self.change_team_formation);formation_button.pack(anchor='w');self.edit_widgets.append((formation_button,'normal'))
        ttk.Label(team_controls,text='Sơ đồ giữ thứ tự 11 cầu thủ và có thể xếp họ trái vị trí. Các mã chưa có mẫu không thể áp dụng.',wraplength=280).pack(anchor='w',pady=(10,0))
        self.team_abbreviation=tk.StringVar()
        ttk.Label(team_controls,textvariable=self.team_abbreviation,wraplength=280).pack(anchor='w',pady=(18,6))
        abbr_button=ttk.Button(team_controls,text='Sửa tên viết tắt trong trận',command=lambda:self.rename_team(abbreviated=True));abbr_button.pack(anchor='w');self.edit_widgets.append((abbr_button,'normal'))
        pitch_panel=ttk.LabelFrame(self.team_view,text='Đội hình ra sân',padding=8);pitch_panel.pack(side='right',fill='both',expand=True,padx=(16,0))
        self.pitch=tk.Canvas(pitch_panel,width=460,height=440,bg='#21683d',highlightthickness=0);self.pitch.pack(fill='both',expand=True)
        self.pitch.bind('<Configure>',lambda event:self.draw_team_pitch())
        self.pitch_players={};self.lineup_slot_pid=None;self.replacement_ids=[]
        self.lineup_selection=tk.StringVar(value='Bấm vào cầu thủ trên sân để chọn người thay thế.')
        ttk.Label(pitch_panel,textvariable=self.lineup_selection,wraplength=440).pack(anchor='w',pady=6)
        self.replacement_picker=ttk.Combobox(pitch_panel,state='readonly',width=36);self.replacement_picker.pack(fill='x');self.edit_widgets.append((self.replacement_picker,'readonly'))
        self.replacement_picker.bind('<MouseWheel>',lambda event:'break')
        replace_button=ttk.Button(pitch_panel,text='Lưu nháp thay cầu thủ',command=self.replace_pitch_player);replace_button.pack(anchor='w',pady=6);self.edit_widgets.append((replace_button,'normal'))
        self.lineup_window=tk.Toplevel(self.team_view);self.lineup_window.title('Sửa đội hình');self.lineup_window.withdraw();self.lineup_window.protocol('WM_DELETE_WINDOW',self.lineup_window.withdraw)
        ttk.Label(self.lineup_window,text='Giữ Ctrl để chọn một cầu thủ đá chính và một cầu thủ dự bị. Vị trí trên sân được giữ nguyên.',wraplength=540,padding=10).pack(anchor='w')
        self.team_players=tk.Listbox(self.lineup_window,width=65,height=20,exportselection=False,selectmode='extended');self.team_players.pack(fill='both',expand=True,padx=10);self.edit_widgets.append((self.team_players,'normal'))
        lineup_actions=ttk.Frame(self.lineup_window,padding=10);lineup_actions.pack(fill='x')
        swap_button=ttk.Button(lineup_actions,text='Đổi đá chính / dự bị',command=self.swap_team_players);swap_button.pack(side='left');self.edit_widgets.append((swap_button,'normal'))
        player_button=ttk.Button(lineup_actions,text='Sửa thông tin cầu thủ',command=self.selected_team_player);player_button.pack(side='left',padx=8);self.edit_widgets.append((player_button,'normal'))
        self.player_view=ttk.Frame(content_panel);self.player_view.pack(fill='both',expand=True)
        right_panel = self.player_view
        preview_panel=ttk.LabelFrame(right_panel,text='Xem trước cầu thủ',padding=8);preview_panel.pack(side='right',fill='y',padx=(10,0))
        self.preview=tk.Canvas(preview_panel,width=470,height=340,bg='#777777',highlightthickness=0);self.preview.pack()
        ttk.Label(preview_panel,text='Thẻ minh họa · chỉ số cập nhật khi chỉnh sửa',wraplength=460).pack(pady=(8,0))
        self.card_images={}
        from PIL import Image, ImageTk
        for style in ('common','rare','legendary_gold','classic','modern_classic','toty2025'):
            self.card_images[style]=[]
            for suffix in ('bc','border_bc'):
                with Image.open(ROOT/'images'/f'card_{style}_{suffix}.png') as img:
                    self.card_images[style].append(ImageTk.PhotoImage(img.resize((280,280),Image.Resampling.LANCZOS)))
        self.save = ttk.Button(left,text='Sao lưu và áp dụng tất cả',command=self.apply,state='disabled'); self.save.pack(side='bottom',anchor='e',pady=(8,0))
        self.form_canvas = tk.Canvas(right_panel, highlightthickness=0)
        horizontal=ttk.Scrollbar(right_panel,orient='horizontal',command=self.form_canvas.xview);horizontal.pack(side='bottom',fill='x')
        scrollbar = ttk.Scrollbar(right_panel, orient='vertical', command=self.form_canvas.yview)
        scrollbar.pack(side='right',fill='y'); self.form_canvas.pack(side='left',fill='both',expand=True)
        self.form_canvas.configure(yscrollcommand=scrollbar.set,xscrollcommand=horizontal.set)
        right = ttk.Frame(self.form_canvas)
        form_window = self.form_canvas.create_window((0,0),window=right,anchor='nw')
        right.bind('<Configure>',lambda _:self.form_canvas.configure(scrollregion=self.form_canvas.bbox('all')))
        self.form_canvas.bind('<Configure>',lambda e:self.form_canvas.itemconfigure(form_window,width=max(e.width,right.winfo_reqwidth())))
        self.title_player = ttk.Label(right, text='Chọn một cầu thủ', font=('Segoe UI', 15, 'bold')); self.title_player.pack(anchor='w', pady=(0,10))
        form_tabs=ttk.Notebook(right);form_tabs.pack(fill='both',expand=True);self.form_tabs=form_tabs
        basic_tab=ttk.Frame(form_tabs,padding=8);appearance_tab=ttk.Frame(form_tabs,padding=8);stats_tab=ttk.Frame(form_tabs,padding=8)
        form_tabs.add(basic_tab,text='Thông tin');form_tabs.add(appearance_tab,text='Ngoại hình & ảnh');form_tabs.add(stats_tab,text='Chỉ số')
        card_panel=ttk.LabelFrame(basic_tab,text='Kiểu thẻ cầu thủ',padding=10);card_panel.pack(fill='x',pady=(0,8))
        self.vars['card_type']=tk.StringVar();self.vars['card_year']=tk.StringVar()
        ttk.Label(card_panel,text='Kiểu thẻ').grid(row=0,column=0,sticky='w',padx=4)
        card_field=ttk.Combobox(card_panel,textvariable=self.vars['card_type'],values=[f'{i} - {name}' for i,name in CARD_TYPES.items()],state='readonly',width=26)
        card_field.grid(row=1,column=0,sticky='ew',padx=4);self.edit_widgets.append((card_field,'readonly'))
        card_field.bind('<<ComboboxSelected>>',self.card_type_changed)
        ttk.Label(card_panel,text='Năm Special').grid(row=0,column=1,sticky='w',padx=4)
        self.card_year_field=ttk.Entry(card_panel,textvariable=self.vars['card_year'],width=10);self.card_year_field.grid(row=1,column=1,sticky='w',padx=4);self.edit_widgets.append((self.card_year_field,'normal'))
        ttk.Label(card_panel,text='Thẻ Special dùng huấn luyện viên Special.').grid(row=1,column=2,sticky='w',padx=8)
        card_panel.columnconfigure(0,weight=1)
        basic = ttk.LabelFrame(basic_tab, text='Thông tin cầu thủ', padding=10); basic.pack(fill='x')
        for col,(key,label) in enumerate([('first','Tên'),('last','Họ / tên hiển thị'),('country','Mã quốc gia'),('height','Chiều cao (cm)'),('foot','Chân thuận'),('position','Vị trí')]):
            row=(col//3)*2;column=col%3
            ttk.Label(basic,text=label).grid(row=row,column=column,sticky='w',padx=4,pady=(8,0)); var=tk.StringVar();self.vars[key]=var
            if key == 'country': field=ttk.Combobox(basic,textvariable=var,values=[f'{i} - {name}' for i,name in COUNTRIES.items()],width=8)
            elif key == 'foot': field=ttk.Combobox(basic,textvariable=var,values=[f'{i} - {name}' for i,name in FEET.items()],width=15,state='readonly')
            elif key == 'position': field=ttk.Combobox(basic,textvariable=var,values=[f'{i} - {name}' for i,(name,_) in POSITIONS.items()],width=15,state='readonly')
            else: field=ttk.Entry(basic,textvariable=var,width=15)
            field.grid(row=row+1,column=column,sticky='ew',padx=4);basic.columnconfigure(column,weight=1)
            self.edit_widgets.append((field,'readonly' if key in ('foot','position') else 'normal'))
        country_button=ttk.Button(basic,text='Tìm quốc gia',command=self.show_country_picker);country_button.grid(row=1,column=3,sticky='w',padx=4);self.edit_widgets.append((country_button,'normal'))
        info = ttk.LabelFrame(appearance_tab, text='Ngoại hình, ảnh và tên trong game', padding=10); info.pack(fill='x')
        self.vars['socks'] = tk.StringVar()
        ttk.Label(info, text='Độ dài tất').grid(row=3,column=0,sticky='w',padx=4,pady=(8,0))
        socks_field=ttk.Combobox(info,textvariable=self.vars['socks'],values=[f'{i} - {name}' for i,name in SOCKS.items()],state='readonly',width=22);socks_field.grid(row=4,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((socks_field,'readonly'))
        self.vars['body'] = tk.StringVar()
        ttk.Label(info, text='Thân hình (chưa thử trong trận)').grid(row=3,column=2,columnspan=2,sticky='w',padx=4,pady=(8,0))
        body_field=ttk.Combobox(info,textvariable=self.vars['body'],values=[f'{i} - {name}' for i,name in BODY_TYPES.items()],state='readonly',width=22);body_field.grid(row=4,column=2,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((body_field,'readonly'))
        self.vars['face'] = tk.StringVar()
        ttk.Label(info, text='Mẫu đầu chung (thử nghiệm)').grid(row=5,column=0,columnspan=2,sticky='w',padx=4,pady=(8,0))
        face_field=ttk.Combobox(info,textvariable=self.vars['face'],values=[f'{i} - Mẫu {i}' for i in range(13)],state='readonly',width=22);face_field.grid(row=6,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((face_field,'readonly'))
        gallery_button=ttk.Button(info,text='Xem ảnh tham khảo',command=self.show_face_gallery);gallery_button.grid(row=6,column=2,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((gallery_button,'normal'))
        self.vars['hair'] = tk.StringVar()
        ttk.Label(info, text='Kiểu tóc (mã thử nghiệm)').grid(row=8,column=0,columnspan=2,sticky='w',padx=4,pady=(8,0))
        hair_field=ttk.Combobox(info,textvariable=self.vars['hair'],values=[f'{i} - Kiểu {i}' for i in range(32)],state='readonly',width=22);hair_field.grid(row=9,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((hair_field,'readonly'))
        hair_gallery=ttk.Button(info,text='Ảnh kiểu tóc',command=lambda:self.show_style_gallery('hair'));hair_gallery.grid(row=9,column=2,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((hair_gallery,'normal'))
        self.vars['hair_color'] = tk.StringVar()
        ttk.Label(info, text='Màu tóc').grid(row=10,column=0,columnspan=2,sticky='w',padx=4,pady=(8,0))
        color_field=ttk.Combobox(info,textvariable=self.vars['hair_color'],values=[f'{i} - {name}' for i,name in enumerate(HAIR_COLORS)],state='readonly',width=22);color_field.grid(row=11,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((color_field,'readonly'))
        self.vars['beard'] = tk.StringVar()
        ttk.Label(info, text='Kiểu râu').grid(row=12,column=0,columnspan=2,sticky='w',padx=4,pady=(8,0))
        beard_field=ttk.Combobox(info,textvariable=self.vars['beard'],values=[f'{i} - {name}' for i,name in enumerate(BEARD_STYLES)],state='readonly',width=22);beard_field.grid(row=13,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((beard_field,'readonly'))
        beard_gallery=ttk.Button(info,text='Ảnh kiểu râu',command=lambda:self.show_style_gallery('beard'));beard_gallery.grid(row=13,column=2,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((beard_gallery,'normal'))
        self.vars['nickname'] = tk.StringVar()
        ttk.Label(info, text='Tên ngắn / biệt danh trong game').grid(row=14,column=0,columnspan=3,sticky='w',padx=4,pady=(8,0))
        nickname_field=ttk.Entry(info,textvariable=self.vars['nickname'],width=24);nickname_field.grid(row=15,column=0,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((nickname_field,'normal'))
        copy_name=ttk.Button(info,text='Dùng họ làm tên ngắn',command=lambda:self.vars['nickname'].set(self.vars['last'].get()));copy_name.grid(row=15,column=2,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((copy_name,'normal'))
        self.vars['avatar'] = tk.StringVar()
        ttk.Label(info, text='Thêm / thay avatar cầu thủ').grid(row=16,column=0,columnspan=2,sticky='w',padx=4,pady=(8,0))
        avatar_field=ttk.Entry(info,textvariable=self.vars['avatar'],state='readonly');avatar_field.grid(row=17,column=0,columnspan=3,sticky='ew',padx=4);self.edit_widgets.append((avatar_field,'readonly'))
        avatar_button=ttk.Button(info,text='Chọn ảnh…',command=self.choose_avatar);avatar_button.grid(row=17,column=3,sticky='w',padx=4);self.edit_widgets.append((avatar_button,'normal'))
        clear_avatar=ttk.Button(info,text='Bỏ ảnh chọn',command=lambda:self.vars['avatar'].set(''));clear_avatar.grid(row=17,column=4,columnspan=2,sticky='w',padx=4);self.edit_widgets.append((clear_avatar,'normal'))
        self.vars['commentary'] = tk.StringVar(value=commentary.DEFAULT)
        ttk.Label(info, text='Tên bình luận tiếng Anh có sẵn').grid(row=18,column=0,columnspan=3,sticky='w',padx=4,pady=(8,0))
        self.commentary_field=ttk.Combobox(info,textvariable=self.vars['commentary'],state='readonly',width=32)
        self.commentary_field.grid(row=19,column=0,columnspan=3,sticky='ew',padx=4);self.edit_widgets.append((self.commentary_field,'readonly'))
        voice_search=ttk.Button(info,text='Tìm tên',command=self.show_commentary_picker);voice_search.grid(row=19,column=3,sticky='w',padx=4);self.edit_widgets.append((voice_search,'normal'))
        ttk.Label(info,text='Tên hiển thị không đổi.').grid(row=19,column=4,columnspan=2,sticky='w',padx=4)
        self.body_preview = tk.Canvas(info, width=98, height=94, highlightthickness=0, background='#f0f0f0')
        self.body_preview.grid(row=3,column=4,rowspan=2,columnspan=2,padx=4)
        self.vars['body'].trace_add('write', self.draw_body_preview)
        ratings = ttk.Frame(stats_tab); ratings.pack(fill='x', pady=(8,0))
        self.vars['rating'] = tk.StringVar(value='—'); self.vars['current_rating'] = tk.StringVar(value='—')
        ttk.Label(ratings, text='OVR gốc (thô):').pack(side='left'); ttk.Label(ratings, textvariable=self.vars['rating'], font=('Segoe UI', 11, 'bold')).pack(side='left',padx=(5,20))
        ttk.Label(ratings, text='OVR đội hình hiện tại:').pack(side='left'); ttk.Label(ratings, textvariable=self.vars['current_rating'], font=('Segoe UI', 11, 'bold')).pack(side='left',padx=5)
        self.copy_button=ttk.Button(ratings, text='Áp dụng chỉ số gốc → hiện tại', command=self.copy_base);self.copy_button.pack(side='right');self.edit_widgets.append((self.copy_button,'normal'))
        stats = ttk.LabelFrame(stats_tab, text='Chỉ số lưu trong game', padding=10); stats.pack(fill='both', expand=True, pady=12)
        self.stat_headers=[]
        for j,text in enumerate(('Chỉ số','OVR Gốc','OVR nâng cấp')):
            header=ttk.Label(stats,text=text,font=('Segoe UI',9,'bold'));header.grid(row=0,column=j,sticky='w',padx=8,pady=3);self.stat_headers.append(header)
        self.statvars = [[tk.StringVar() for _ in STATS] for _ in range(3)]
        self.selected_group = None
        self.vars['position'].trace_add('write', self.position_changed)
        for group in self.statvars[:2]:
            for var in group: var.trace_add('write', self.update_rating)
        self.current_fields=[]
        self.pst_widgets=[]
        for row, i in enumerate(STAT_DISPLAY_ORDER, start=1):
            name = STATS[i]
            ttk.Label(stats,text=name).grid(row=row,column=0,sticky='w',padx=8,pady=3)
            for j in range(2):
                field=ttk.Entry(stats,textvariable=self.statvars[j][i],width=14);field.grid(row=row,column=j+1,padx=8,pady=3);self.edit_widgets.append((field,'normal'))
                if j: self.current_fields.append(field);self.pst_widgets.append(field)
        for key in ('first','last','nickname','avatar','country','height','foot','position','socks','body','face','hair','hair_color','beard','commentary','card_type','card_year'):self.vars[key].trace_add('write',self.record_draft)
        for group in self.statvars:
            for var in group:var.trace_add('write',self.record_draft)
        for key in ('first','last','nickname','avatar','country','height','foot','position','card_type','card_year'):
            self.vars[key].trace_add('write',self.draw_player_preview)
        for group in self.statvars[:2]:
            for var in group:var.trace_add('write',self.draw_player_preview)
        self.draw_player_preview()
        def scroll_form(event):
            self.form_canvas.yview_scroll(-int(event.delta / 120), 'units')
            return 'break'
        def bind_scroll(widget):
            widget.bind('<MouseWheel>', scroll_form)
            for child in widget.winfo_children(): bind_scroll(child)
        bind_scroll(right)
        self.form_canvas.bind('<MouseWheel>', scroll_form)

    def build_transfer_view(self, parent):
        self.transfer_view=ttk.Frame(parent,padding=12)
        view=self.transfer_view
        ttk.Label(view,text='Chuyển nhượng cầu thủ',font=('Segoe UI',18,'bold')).pack(anchor='w')
        ttk.Label(view,text='Chuyển trực tiếp, không trừ tiền. Lưu nháp các lượt chuyển rồi bấm Sao lưu và áp dụng tất cả.',wraplength=650).pack(anchor='w',pady=(4,10))
        grid=ttk.Frame(view);grid.pack(fill='both',expand=True)
        grid.columnconfigure(0,weight=1);grid.columnconfigure(1,weight=1);grid.rowconfigure(4,weight=1)
        ttk.Label(grid,text='Nguồn cầu thủ').grid(row=0,column=0,sticky='w')
        ttk.Label(grid,text='Đội nhận cầu thủ').grid(row=0,column=1,sticky='w',padx=(12,0))
        self.transfer_source=ttk.Combobox(grid,state='readonly',width=40)
        self.transfer_destination=ttk.Combobox(grid,state='readonly',width=40)
        self.transfer_source.grid(row=1,column=0,sticky='ew',pady=5)
        self.transfer_destination.grid(row=1,column=1,sticky='ew',padx=(12,0),pady=5)
        self.transfer_source.bind('<<ComboboxSelected>>',lambda event:self.refresh_transfer_players())
        self.transfer_destination.bind('<<ComboboxSelected>>',lambda event:self.refresh_transfer_choices())
        self.transfer_search=tk.StringVar();self.transfer_search.trace_add('write',lambda *_:self.refresh_transfer_players())
        search=ttk.Entry(grid,textvariable=self.transfer_search)
        search.grid(row=2,column=0,sticky='ew',pady=5)
        ttk.Label(grid,text='Tìm theo tên hoặc ID cầu thủ').grid(row=3,column=0,sticky='w')
        self.transfer_destination_info=tk.StringVar(value='Kết nối điện thoại để tải dữ liệu.')
        ttk.Label(grid,textvariable=self.transfer_destination_info).grid(row=3,column=1,sticky='w',padx=(12,0))
        source_box=ttk.Frame(grid);source_box.grid(row=4,column=0,sticky='nsew',pady=5)
        target_box=ttk.Frame(grid);target_box.grid(row=4,column=1,sticky='nsew',padx=(12,0),pady=5)
        self.transfer_players=tk.Listbox(source_box,height=10,exportselection=False)
        self.transfer_roster=tk.Listbox(target_box,height=10,exportselection=False)
        for frame,listing in ((source_box,self.transfer_players),(target_box,self.transfer_roster)):
            scrollbar=ttk.Scrollbar(frame,orient='vertical',command=listing.yview);scrollbar.pack(side='right',fill='y')
            listing.pack(side='left',fill='both',expand=True);listing.configure(yscrollcommand=scrollbar.set)
        self.transfer_players.bind('<<ListboxSelect>>',lambda event:self.refresh_transfer_choices())
        ttk.Label(grid,text='Dự bị thay người rời đội nếu cần').grid(row=5,column=0,sticky='w')
        ttk.Label(grid,text='Vị trí ở đội nhận').grid(row=5,column=1,sticky='w',padx=(12,0))
        self.transfer_replacement=ttk.Combobox(grid,state='readonly')
        self.transfer_placement=ttk.Combobox(grid,state='readonly')
        self.transfer_replacement.grid(row=6,column=0,sticky='ew',pady=5)
        self.transfer_placement.grid(row=6,column=1,sticky='ew',padx=(12,0),pady=5)
        self.transfer_details=tk.StringVar(value='Chọn nguồn, cầu thủ và đội nhận.')
        ttk.Label(grid,textvariable=self.transfer_details,wraplength=650).grid(row=7,column=0,columnspan=2,sticky='w',pady=6)
        actions=ttk.Frame(grid);actions.grid(row=8,column=0,columnspan=2,sticky='w',pady=6)
        self.transfer_stage_button=ttk.Button(actions,text='Lưu nháp chuyển nhượng',command=self.stage_transfer)
        self.transfer_stage_button.pack(side='left')
        discard=ttk.Button(actions,text='Bỏ tất cả thay đổi nháp',command=self.discard_changes)
        discard.pack(side='left',padx=10)
        ttk.Label(grid,text='Các lượt chuyển đang chờ áp dụng').grid(row=9,column=0,columnspan=2,sticky='w')
        self.transfer_pending=tk.Listbox(grid,height=4,exportselection=False)
        self.transfer_pending.grid(row=10,column=0,columnspan=2,sticky='ew',pady=5)
        for combo in (self.transfer_source,self.transfer_destination,self.transfer_replacement,self.transfer_placement):
            combo.bind('<MouseWheel>',lambda event:'break')
            combo.bind('<Button-4>',lambda event:'break');combo.bind('<Button-5>',lambda event:'break')
            self.edit_widgets.append((combo,'readonly'))
        for widget in (search,self.transfer_players,self.transfer_roster,self.transfer_pending,self.transfer_stage_button,discard):
            self.edit_widgets.append((widget,'normal'))
        self.transfer_source_ids=[];self.transfer_destination_ids=[];self.transfer_player_ids=[]
        self.transfer_replacement_ids=[None];self.transfer_placement_ids=[None]

    def transfer_tab_changed(self,event=None):
        if not hasattr(self,'player_view'):return
        if self.tabs.index(self.tabs.select())==3:
            self.player_view.pack_forget();self.team_view.pack_forget()
            self.transfer_view.pack(fill='both',expand=True);self.refresh_transfer_teams()
        elif self.transfer_view.winfo_manager():
            self.transfer_view.pack_forget()
            if self.tabs.index(self.tabs.select())==2 and self.team_list.curselection():self.selected_team()
            else:self.player_view.pack(fill='both',expand=True)

    def transfer_team_name(self, tid):
        if tid is None:return 'Tất cả cầu thủ chưa sở hữu'
        if tid==transfers.MY_TEAM:return 'Đội của tôi'
        return self.team_names_preview().get(str(tid),f'CLB {tid}')

    def refresh_transfer_teams(self):
        source=self.transfer_source_ids[self.transfer_source.current()] if self.transfer_source.current()>=0 else None
        destination=self.transfer_destination_ids[self.transfer_destination.current()] if self.transfer_destination.current()>=0 else transfers.MY_TEAM
        clubs=sorted(transfers.club_ids(self.team_catalog,self.draft_team_blob or self.native_team_blob) & set(self.native_teams),key=lambda tid:search_text(self.transfer_team_name(tid))) if self.profile is not None and hasattr(self,'native_team_blob') else []
        self.transfer_source_ids=[None,transfers.MY_TEAM,*clubs];self.transfer_destination_ids=[transfers.MY_TEAM,*clubs]
        self.transfer_source['values']=[self.transfer_team_name(tid) for tid in self.transfer_source_ids]
        self.transfer_destination['values']=[self.transfer_team_name(tid) for tid in self.transfer_destination_ids]
        self.transfer_source.current(self.transfer_source_ids.index(source) if source in self.transfer_source_ids else 0)
        self.transfer_destination.current(self.transfer_destination_ids.index(destination) if destination in self.transfer_destination_ids else 0)
        self.transfer_pending.delete(0,'end')
        for plan in self.transfer_drafts:
            self.transfer_pending.insert('end',f'{self.team_player_name(plan["pid"])} · {self.transfer_team_name(plan["source"])} → {self.transfer_team_name(plan["destination"])}')
        self.refresh_transfer_players()

    def refresh_transfer_players(self):
        if not hasattr(self,'transfer_players'):return
        selected=self.transfer_player_ids[self.transfer_players.curselection()[0]] if self.transfer_players.curselection() else None
        self.transfer_players.delete(0,'end');self.transfer_player_ids=[]
        if self.profile is None or self.catalog is None:return
        source=self.transfer_source_ids[self.transfer_source.current()]
        owned=set(self.profile['Prf']['DrT']['Man']['LU'])
        ids=owned if source==transfers.MY_TEAM else (set(map(int,self.catalog['players']))-owned if source is None else {p['pid'] for p in self.native_teams[source]['players']}-owned)
        term=search_text(self.transfer_search.get())
        rows=[]
        for pid in ids:
            if pid not in self.offsets:continue
            draft=self.drafts.get(pid);name=(draft['first']+' '+draft['last']) if draft else self.team_player_name(pid)
            if term and term not in search_text(name) and term not in str(pid):continue
            rows.append((search_text(name),pid,f'{name} · {pid}'))
        for _,pid,label in sorted(rows):
            self.transfer_player_ids.append(pid);self.transfer_players.insert('end',label)
        if selected in self.transfer_player_ids:self.transfer_players.selection_set(self.transfer_player_ids.index(selected))
        self.refresh_transfer_choices()

    def refresh_transfer_choices(self):
        if self.profile is None or self.catalog is None or self.transfer_destination.current()<0:return
        pid=self.transfer_player_ids[self.transfer_players.curselection()[0]] if self.transfer_players.curselection() else None
        source=self.transfer_source_ids[self.transfer_source.current()];destination=self.transfer_destination_ids[self.transfer_destination.current()]
        owned=self.profile['Prf']['DrT']['Man']['LU']
        def group(player):
            card=next((p for p in self.profile['Prf']['PrPs']['PrPl'] if p['PID']==player and 1 in p.get('PPt',[])),None)
            return card['PGP'] if card else self.catalog['players'][str(player)]['position_group']
        source_rows=[{'pid':p,'flags':int(i<11)} for i,p in enumerate(owned)] if source==transfers.MY_TEAM else self.native_teams.get(source,{}).get('players',[])
        candidates=[]
        if destination!=transfers.MY_TEAM and pid in [p['pid'] for p in source_rows[:11]]:
            candidates=[p['pid'] for p in source_rows[11:] if p['flags']==0 and (group(p['pid'])==0)==(group(pid)==0)]
        self.transfer_replacement_ids=[None,*candidates]
        self.transfer_replacement['values']=['Tự chọn dự bị phù hợp',*[f'{self.team_player_name(p)} · {p}' for p in candidates]];self.transfer_replacement.current(0)
        target_rows=[{'pid':p} for p in owned] if destination==transfers.MY_TEAM else self.native_teams[destination]['players']
        candidates=[p['pid'] for p in target_rows[:11] if pid is not None and p['pid']!=pid and (group(p['pid'])==0)==(group(pid)==0)]
        if pid in [p['pid'] for p in target_rows]:candidates=[]
        self.transfer_placement_ids=[None,*candidates]
        self.transfer_placement['values']=['Dự bị / giữ vị trí hiện có',*[f'Đá chính · thay {self.team_player_name(p)} · {p}' for p in candidates]];self.transfer_placement.current(0)
        self.transfer_roster.delete(0,'end')
        for i,row in enumerate(target_rows):
            p=row['pid'];label=f'{"Đá chính" if i<11 else "Dự bị"} · {self.team_player_name(p)} · {p}'
            if destination!=transfers.MY_TEAM and p in owned:label+=' · đang thuộc Đội của tôi'
            self.transfer_roster.insert('end',label)
        count=len(target_rows);after=count+int(pid is not None and pid not in [p['pid'] for p in target_rows])
        capacity=transfers.squad_capacity(self.profile,self.config) if destination==transfers.MY_TEAM and self.config else 64
        self.transfer_destination_info.set(f'{self.transfer_team_name(destination)} · {count}/{capacity} cầu thủ · sau chuyển: {after}')
        notice=' Khi chuyển khỏi Đội của tôi, thẻ sở hữu hiện tại bị bỏ; CLB dùng chỉ số gốc.' if source==transfers.MY_TEAM else ''
        if destination==transfers.MY_TEAM and source!=transfers.MY_TEAM and pid is not None:
            clubs=transfers.club_ids(self.team_catalog,self.draft_team_blob or self.native_team_blob)
            has_club=any(any(row['pid']==pid for row in self.native_teams[tid]['players']) for tid in clubs & set(self.native_teams))
            notice=' Giữ đăng ký CLB cũ để cầu thủ trở về khi Release trong game.' if has_club else ' Cầu thủ chưa có CLB để trở về khi Release.'
        self.transfer_details.set((f'{self.team_player_name(pid)} → {self.transfer_team_name(destination)}.' if pid is not None else 'Chọn cầu thủ trong danh sách nguồn.')+notice)

    def stage_transfer(self):
        if self.busy or self.profile is None:return
        if not self.transfer_players.curselection() or self.transfer_destination.current()<0:
            messagebox.showinfo('Chọn cầu thủ','Chọn cầu thủ nguồn và đội nhận trước khi lưu nháp.');return
        pid=self.transfer_player_ids[self.transfer_players.curselection()[0]]
        source=self.transfer_source_ids[self.transfer_source.current()];destination=self.transfer_destination_ids[self.transfer_destination.current()]
        try:
            result=transfers.move(self.profile,self.catalog,self.draft_team_blob or self.native_team_blob,self.draft_links_blob or self.native_links_blob,self.team_catalog,transfers.squad_capacity(self.profile,self.config),pid=pid,source=source,destination=destination,
                                  source_replacement=self.transfer_replacement_ids[max(0,self.transfer_replacement.current())],target_starter=self.transfer_placement_ids[max(0,self.transfer_placement.current())])
        except (ValueError,KeyError) as error:
            messagebox.showerror('Không thể chuyển nhượng',error_message(error));return
        self.profile,self.catalog,self.draft_team_blob,self.draft_links_blob,affected=result
        self.native_teams=team_data.read_tables(self.draft_team_blob,self.draft_links_blob)
        for tid in affected:self.team_drafts.setdefault(tid,{})['lineup']=True
        self.transfer_drafts.append({'pid':pid,'source':source,'destination':destination})
        self.current_pid=None;self.original_form=None;self.selected_group=None
        self.update_pending();self.fill_list();self.fill_all_list();self.fill_teams();self.update_owned_fields();self.refresh_transfer_teams()
        self.status.set('Đã lưu nháp chuyển nhượng. Bấm Sao lưu và áp dụng tất cả để lưu vào game.')

    def discard_changes(self):
        if self.busy or self.loaded_profile is None:return
        if not messagebox.askyesno('Bỏ tất cả nháp','Bỏ toàn bộ thay đổi cầu thủ, đội bóng và chuyển nhượng chưa áp dụng?'):return
        self.profile,self.catalog=self.loaded_profile,self.loaded_catalog
        self.native_teams=team_data.read_tables(self.native_team_blob,self.native_links_blob)
        self.reset_drafts();self.status.set('Đã bỏ tất cả thay đổi nháp. Dữ liệu game chưa bị thay đổi.')

    def animate_spinner(self):
        self.spinner.delete('all')
        for i in range(12):
            angle = math.pi * 2 * i / 12
            shade = 55 + ((i - self.spinner_step) % 12) * 14
            x, y = 12 + 8 * math.sin(angle), 12 - 8 * math.cos(angle)
            self.spinner.create_oval(x-2, y-2, x+2, y+2, fill=f'#{shade:02x}{shade:02x}{shade:02x}', outline='')
        self.spinner_step = (self.spinner_step + 1) % 12
        self.spinner_job = self.after(80, self.animate_spinner)

    def run(self, fn, message='Đang xử lý, vui lòng chờ…'):
        self.busy = True
        self.spinner.pack(side='right', padx=8)
        self.animate_spinner()
        for widget,_ in self.edit_widgets:widget.configure(state='disabled')
        self.connect.config(state='disabled'); self.save.config(state='disabled'); self.status.set(message)
        def worker():
            try: result=fn(); self.after(0,lambda:self.done(result,None))
            except Exception as e: self.after(0,lambda err=error_message(e):self.done(None,err))
        threading.Thread(target=worker,daemon=True).start()

    def done(self,result,error):
        self.busy = False
        if self.spinner_job is not None:
            self.after_cancel(self.spinner_job); self.spinner_job = None
        self.spinner.pack_forget()
        for widget,state in self.edit_widgets:widget.configure(state=state)
        self.update_owned_fields()
        self.connect.config(state='normal')
        if self.profile is not None: self.save.config(state='normal')
        if error: self.status.set('Không thành công.'); messagebox.showerror('DLS25 Editor',error)
        else:
            if result and (result.startswith('Đã kết nối') or result.startswith('Đã áp dụng')):self.reset_drafts()
            self.status.set(result or 'Hoàn tất.')
            if result and result.startswith(('Đã áp dụng','Đã xuất APK')): messagebox.showinfo('DLS25 Editor',result)

    def close(self):
        if self.busy:
            messagebox.showwarning('Đang xử lý','Hãy đợi thao tác hoàn tất trước khi đóng ứng dụng.')
        elif not (self.drafts or self.team_drafts or self.transfer_drafts) or messagebox.askyesno('Chưa áp dụng','Bạn có thay đổi chưa áp dụng. Đóng ứng dụng và bỏ các thay đổi này?'):
            self.destroy()

    def connect_device(self):
        if (self.drafts or self.team_drafts or self.transfer_drafts) and not messagebox.askyesno('Chưa áp dụng','Kết nối lại sẽ bỏ các thay đổi chưa áp dụng. Tiếp tục?'):
            return
        self.run(self.load, 'Đang kết nối điện thoại, vui lòng chờ…')

    def export_game(self):
        if self.busy:return
        if self.serial is None or self.profile is None:
            messagebox.showinfo('Chưa kết nối','Hãy kết nối điện thoại trước khi xuất APK.');return
        if self.drafts or self.team_drafts or self.transfer_drafts:
            messagebox.showinfo('Chưa áp dụng','Hãy bấm Sao lưu và áp dụng tất cả trước khi xuất để APK có đủ các thay đổi của bạn.');return
        destination=filedialog.asksaveasfilename(parent=self,title='Lưu APK game và đội hình',defaultextension='.apk',
            filetypes=[('Android APK','*.apk')],initialfile=datetime.datetime.now().strftime('DLS25_game_va_doi_hinh_%Y%m%d_%H%M%S.apk'),confirmoverwrite=False)
        if not destination:return
        def work():
            import export_apk
            output=export_apk.export_from_phone(self.serial,Path(destination))
            return f'Đã xuất APK game và đội hình:\n{output}\n\nGửi tệp này cho máy khác và cài mới để nhận hồ sơ đã chỉnh. Cài đè không thay hồ sơ đang có trên máy nhận.'
        self.run(work,'Đang xuất APK game và đội hình, vui lòng chờ…')

    def load(self):
        serial=device(); apk=ensure_apk(serial)
        profile=json.loads(read_private(serial,PROFILE)); data=read_private(serial,'files/players.dat'); raw,offsets=parse_table(data)
        native_team_blob=read_private(serial,'files/teams.dat');native_links_blob=read_private(serial,'files/teamplayerlinks.dat')
        with zipfile.ZipFile(apk) as z:
            catalog=json.loads(z.read(CATALOG)); native=z.read(commentary.LIBRARY); teams=json.loads(z.read(TEAMS))
            abbreviations=team_names.abbreviations(z.read('assets/data/text.pak'))
            logos=team_logo.logo_textures(z.read('assets/data/fe.pak'))
            config=json.loads(z.read(CONFIG)); bundle=json.loads(z.read(PHOTO_BUNDLE)); native_teams=team_data.read_tables(native_team_blob,native_links_blob)
            photo_asset=next(x['asset'] for x in bundle['packs'] if x['identifier']=='PlayerPhotos')
            photo_pack=z.read('assets/'+photo_asset)
        overrides={}
        for item in config['Common']['PlayerPhotos'].get('PhotoOverrides',[]):
            pid,version=item['ID'],item['Version']
            try: overrides[pid]=read_private(serial,f'files/{pid}_{version}.webp')
            except (RuntimeError, ValueError): overrides[pid]=None
        self.photo_pack,self.photo_overrides=photo_pack,overrides
        self.commentary_voices=commentary.voices(native);self.commentary_aliases=commentary.aliases(native);self.native_library=native
        self.commentary_field['values']=(commentary.DEFAULT,*self.commentary_voices)
        self.serial,self.profile,self.catalog,self.raw,self.offsets=serial,profile,catalog,raw,offsets
        self.loaded_profile,self.loaded_catalog,self.config=profile,catalog,config
        self.team_catalog=teams;self.team_abbreviations=abbreviations;self.team_logo_textures=logos;self.native_teams=native_teams;self.native_team_blob=native_team_blob;self.native_links_blob=native_links_blob
        return f'Đã kết nối. Có {len(profile["Prf"]["DrT"]["Man"]["LU"])} cầu thủ trong đội.'

    def reset_drafts(self):
        self.transfer_drafts.clear()
        self.team_drafts.clear();self.draft_team_blob=None;self.draft_links_blob=None
        self.drafts.clear();self.current_pid=None;self.original_form=None;self.selected_group=None
        self.title_player.config(text='Chọn một cầu thủ');self.update_pending();self.fill_list();self.fill_all_list();self.fill_teams();self.update_owned_fields();self.draw_player_preview()
        self.refresh_transfer_teams()

    def update_pending(self):
        self.pending_label.set(f'{len(self.drafts)} cầu thủ · {len(self.team_drafts)} đội · {len(self.transfer_drafts)} chuyển nhượng chờ lưu')

    def team_names_preview(self):
        names=dict(self.team_catalog.get('names',{}))
        names.update({str(tid):values['name'] for tid,values in self.team_drafts.items() if 'name' in values})
        return names

    def stage_team_tables(self, tid, teams, links):
        self.draft_team_blob,self.draft_links_blob=teams,links
        self.native_teams=team_data.read_tables(teams,links)
        self.team_drafts.setdefault(tid,{})['lineup']=True
        self.update_pending();self.selected_team()
        self.status.set('Đã lưu nháp đội bóng. Bấm Sao lưu và áp dụng để lưu vào game.')

    def fill_teams(self):
        if self.catalog is None:return
        self.formation_picker['values']=[f'{code} - {team_data.formation_name(code)}' for code in sorted(team_data.formation_patterns(self.native_teams))]
        self.team_formation.set('')
        self.clear_team_pitch()
        names=self.team_names_preview();ids=set(map(int,names)) | set(self.native_teams)
        for item in self.catalog['players'].values():ids.update(item.get('native_teams',[]))
        term=search_text(self.team_search.get())
        rows=sorted((search_text(names.get(str(t),f'Đội ID {t}')),t) for t in ids if term in search_text(names.get(str(t),f'Đội ID {t}')) or term in str(t))
        self.team_list.delete(0,'end');self.team_players.delete(0,'end');self.team_info.set('Chọn một đội');self.team_player_ids=[];self.team_ids=[t for _,t in rows]
        self.show_team_logo()
        for _,tid in rows:self.team_list.insert('end',f'{names.get(str(tid),f"Đội ID {tid}")}  ·  {tid}')

    def selected_team(self,event=None):
        if not self.team_list.curselection():return
        tid=self.team_ids[self.team_list.curselection()[0]];rows=[];team=self.native_teams.get(tid)
        self.transfer_view.pack_forget()
        codes=sorted(team_data.formation_patterns(self.native_teams)) if team and len(team['players'])>=11 else []
        self.formation_picker['values']=[f'{code} - {team_data.formation_name(code)}' for code in codes]
        self.team_formation.set('')
        self.player_view.pack_forget();self.team_view.pack(fill='both',expand=True)
        self.team_title.config(text=self.team_names_preview().get(str(tid),f'Đội ID {tid}'))
        self.show_team_logo()
        abbr=self.team_drafts.get(tid,{}).get('abbreviation',self.team_abbreviations.get(str(tid),'Chưa có dữ liệu'))
        self.team_abbreviation.set(f'Tên viết tắt: {abbr}')
        self.clear_team_pitch()
        if team is None:
            self.team_info.set('Chưa có bản ghi đội trong dữ liệu native.');self.team_details.set(f'ID đội: {tid}\nChưa có bản ghi đội trong dữ liệu native.');self.team_players.delete(0,'end');self.team_player_ids=[];return
        formation=team_data.formation_name(team['formation'])
        self.team_info.set(f'Sơ đồ: {formation} · {len(team["players"])} cầu thủ')
        self.team_details.set(f'ID đội: {tid}\nSơ đồ: {formation}\nSố cầu thủ: {len(team["players"])}')
        for label in self.formation_picker['values']:
            if label.startswith(f'{team["formation"]} - '):self.team_formation.set(label);break
        for index,entry in enumerate(team['players']):
            pid=entry['pid']
            if pid not in self.offsets or str(pid) not in self.catalog['players']:continue
            off=self.offsets[pid];draft=self.drafts.get(pid)
            name=(draft['first']+' '+draft['last']) if draft else (read_name(self.raw,off,32)+' '+read_name(self.raw,off+32,48)).strip()
            rows.append((pid,f'{"Đá chính" if index < 11 else "Dự bị"} · VT {entry["slot"]} · áo {entry["shirt"]} · {name} · {pid}'))
        self.team_players.delete(0,'end');self.team_player_ids=[pid for pid,_ in rows]
        for _,label in rows:self.team_players.insert('end',label)
        self.draw_team_pitch()

    def show_team_logo(self):
        from PIL import Image, ImageTk
        self.team_logo_canvas.delete('all');self.team_logo_image=None
        self.team_logo_status.set('Chọn đội để xem logo')
        if not self.team_list.curselection():return
        tid=self.team_ids[self.team_list.curselection()[0]]
        draft=self.team_drafts.get(tid,{}).get('logo')
        try:
            if draft:
                image=team_logo.prepare_image(BytesIO(draft))
            elif tid in self.team_logo_textures:
                image=team_logo.decode_texture(self.team_logo_textures[tid])
            else:
                self.team_logo_status.set('Đội này chưa có ảnh logo');return
            self.team_logo_image=ImageTk.PhotoImage(image.resize((96,96),Image.Resampling.LANCZOS))
            self.team_logo_canvas.create_image(50,50,image=self.team_logo_image)
            self.team_logo_status.set('Logo nháp · chưa áp dụng' if draft else 'Logo trong game')
        except (ValueError,OSError,struct.error):
            self.team_logo_status.set('Không thể xem ảnh logo của đội này')

    def team_player_name(self, pid):
        draft=self.drafts.get(pid)
        if draft:return (draft['first']+' '+draft['last']).strip()
        if self.offsets and pid in self.offsets:
            off=self.offsets[pid]
            return (read_name(self.raw,off,32)+' '+read_name(self.raw,off+32,48)).strip()
        return self.catalog.get('players',{}).get(str(pid),{}).get('name',f'ID {pid}') if self.catalog else f'ID {pid}'

    def clear_team_pitch(self):
        self.pitch.delete('all');self.pitch_players={};self.lineup_slot_pid=None
        self.replacement_ids=[];self.replacement_picker.set('');self.replacement_picker['values']=()
        self.lineup_selection.set('Bấm vào cầu thủ trên sân để chọn người thay thế.')

    def draw_team_pitch(self):
        self.pitch.delete('all');self.pitch_players={}
        if not self.team_list.curselection():return
        team=self.native_teams.get(self.team_ids[self.team_list.curselection()[0]])
        if not team:return
        w=max(240,self.pitch.winfo_width());h=max(240,self.pitch.winfo_height())
        self.pitch.create_rectangle(18,18,w-18,h-18,outline='white')
        self.pitch.create_line(18,h/2,w-18,h/2,fill='white')
        self.pitch.create_oval(w/2-40,h/2-40,w/2+40,h/2+40,outline='white')
        for y1,y2 in ((18,70),(h-70,h-18)):
            self.pitch.create_rectangle(w*.32,y1,w*.68,y2,outline='white')
        positions=team_data.lineup_positions(team)
        for entry in team['players'][:11]:
            position=positions.get(entry['pid'])
            if position is None:
                self.pitch.create_text(w/2,32,text='Có mã vị trí chưa hỗ trợ hiển thị.',fill='white');continue
            x,y=40+position[0]*(w-80),18+position[1]*(h-50)
            pid=entry['pid'];tag=f'player_{pid}'
            neighbors=[abs(position[0]-p[0])*(w-80) for other,p in positions.items() if other!=pid and p[1]==position[1]]
            label_width=min(110,min(neighbors)-2) if neighbors else 110
            self.pitch.create_oval(x-13,y-15,x+13,y+11,fill='#f9d65c' if pid==self.lineup_slot_pid else '#edf3ff',outline='',tags=tag)
            self.pitch.create_text(x,y-2,text=str(entry['shirt']),tags=tag)
            self.pitch.create_text(x,y+17,text=self.team_player_name(pid),width=label_width,anchor='n',fill='white',font=('Segoe UI',8 if label_width<80 else 9,'bold'),tags=tag)
            self.pitch.tag_bind(tag,'<Button-1>',lambda event,p=pid:self.select_pitch_player(p))
            self.pitch_players[pid]=(x,y)

    def select_pitch_player(self, pid):
        if self.busy or not self.team_list.curselection():return
        team=self.native_teams.get(self.team_ids[self.team_list.curselection()[0]])
        if not team or pid not in [p['pid'] for p in team['players'][:11]]:return
        self.lineup_slot_pid=pid
        self.replacement_ids=[p['pid'] for p in team['players'][11:] if p['flags']==0]
        self.replacement_picker['values']=[f'{self.team_player_name(p)} · {p}' for p in self.replacement_ids]
        self.replacement_picker.set('')
        self.lineup_selection.set(f'Thay {self.team_player_name(pid)} bằng cầu thủ dự bị:' if self.replacement_ids else 'Đội này không có cầu thủ dự bị có thể thay.')
        self.draw_team_pitch()

    def replace_pitch_player(self):
        if self.busy or not self.team_list.curselection():return
        index=self.replacement_picker.current()
        if self.lineup_slot_pid is None or index<0:
            messagebox.showinfo('Chọn cầu thủ','Bấm vào cầu thủ trên sân và chọn cầu thủ dự bị thay vào.');return
        tid=self.team_ids[self.team_list.curselection()[0]]
        try:
            teams=self.draft_team_blob or self.native_team_blob
            links=team_data.swap_lineup(teams,self.draft_links_blob or self.native_links_blob,tid,self.lineup_slot_pid,self.replacement_ids[index])
        except ValueError as e:
            messagebox.showerror('Không thể đổi đội hình',error_message(e));return
        self.stage_team_tables(tid,teams,links)

    def show_team_lineup(self):
        if not self.team_list.curselection() or not self.team_player_ids:
            messagebox.showinfo('Chọn đội','Hãy chọn đội có dữ liệu cầu thủ.');return
        self.lineup_window.deiconify();self.lineup_window.lift()

    def rename_team(self, abbreviated=False):
        if not self.team_list.curselection():
            messagebox.showinfo('Chọn đội','Hãy chọn một đội trong danh sách.');return
        tid=self.team_ids[self.team_list.curselection()[0]]
        field='abbreviation' if abbreviated else 'name'
        current=self.team_drafts.get(tid,{}).get(field,self.team_abbreviations.get(str(tid),'')) if abbreviated else self.team_names_preview().get(str(tid),'')
        name=simpledialog.askstring('Sửa tên viết tắt trong trận' if abbreviated else 'Sửa tên đội','Tên mới (tối đa 40 đơn vị UTF-16):',initialvalue=current,parent=self)
        if name is None:return
        name=name.strip()
        if not name or '\0' in name or len(name.encode('utf-16le'))>80:
            messagebox.showerror('Tên không hợp lệ','Hãy nhập tên không rỗng, tối đa 40 đơn vị UTF-16.');return
        self.team_drafts.setdefault(tid,{})[field]=name
        self.update_pending();self.fill_teams()
        self.team_list.selection_set(self.team_ids.index(tid));self.selected_team()
        self.status.set('Đã lưu nháp tên đội. Bấm Sao lưu và áp dụng để lưu vào game.')

    def change_team_logo(self, from_url=False):
        if not self.team_list.curselection():
            messagebox.showinfo('Chọn đội','Hãy chọn một đội trong danh sách.');return
        tid=self.team_ids[self.team_list.curselection()[0]]
        if from_url:
            path=simpledialog.askstring('Logo từ URL','Nhập liên kết trực tiếp đến ảnh logo (http/https):',parent=self)
        else:
            path=filedialog.askopenfilename(title='Chọn ảnh logo',filetypes=[('Ảnh','*.png *.jpg *.jpeg *.webp'),('Tất cả','*.*')])
        if not path:return
        def work():
            from PIL import Image
            data=team_logo.download_image(path).getvalue() if from_url else Path(path).read_bytes()
            with Image.open(BytesIO(data)) as image:
                if image.width*image.height>40_000_000:raise ValueError('Ảnh logo quá lớn.')
                image.verify()
            self.team_drafts.setdefault(tid,{})['logo']=data
            self.after(0,self.update_pending)
            self.after(0,self.show_team_logo)
            return 'Đã lưu nháp logo. Bấm Sao lưu và áp dụng để lưu vào game.'
        self.run(work)

    def selected_team_player(self,event=None):
        if len(self.team_players.curselection()) == 1:
            self.lineup_window.withdraw();self.select_player(self.team_player_ids[self.team_players.curselection()[0]])

    def swap_team_players(self):
        selected=self.team_players.curselection()
        if len(selected)!=2 or not self.team_list.curselection():
            messagebox.showinfo('Chọn cầu thủ','Giữ Ctrl và chọn một cầu thủ đá chính cùng một cầu thủ dự bị.');return
        tid=self.team_ids[self.team_list.curselection()[0]]
        try:
            teams=self.draft_team_blob or self.native_team_blob
            new_links=team_data.swap_lineup(teams,self.draft_links_blob or self.native_links_blob,tid,*(self.team_player_ids[i] for i in selected))
        except ValueError as e:
            messagebox.showerror('Không thể đổi đội hình',error_message(e));return
        self.stage_team_tables(tid,teams,new_links)

    def change_team_formation(self):
        if not self.team_list.curselection():
            messagebox.showinfo('Chọn đội','Hãy chọn một đội trong danh sách.');return
        tid=self.team_ids[self.team_list.curselection()[0]]
        try:
            formation=parse_integer(self.team_formation.get().split(' - ',1)[0], 'Sơ đồ đội hình')
            new_teams,new_links=team_data.change_formation(self.draft_team_blob or self.native_team_blob,self.draft_links_blob or self.native_links_blob,tid,formation)
        except ValueError as e:
            messagebox.showerror('Không thể đổi sơ đồ',error_message(e));return
        self.stage_team_tables(tid,new_teams,new_links)

    def fill_list(self):
        if self.profile is None:return
        q=self.search.get().casefold(); self.lst.delete(0,'end');self.ids=[]
        for pid in self.profile['Prf']['DrT']['Man']['LU']:
            if pid not in self.offsets:continue
            o=self.offsets[pid]; draft=self.drafts.get(pid);name=(draft['first']+' '+draft['last']) if draft else (read_name(self.raw,o,32)+' '+read_name(self.raw,o+32,48))
            if q not in name.casefold() and q not in str(pid):continue
            self.ids.append(pid);self.lst.insert('end',f'{"● " if draft else ""}{name}  ·  {pid}')
        if self.current_pid in self.ids:self.lst.selection_set(self.ids.index(self.current_pid))

    def fill_all_list(self):
        if self.catalog is None:return
        term=search_text(self.all_search.get());names=self.team_catalog.get('names',{});national=set(self.team_catalog.get('national_ids',[]))
        rows=[]
        for key,item in self.catalog['players'].items():
            pid=int(key)
            if pid not in self.offsets:continue
            off=self.offsets[pid];draft=self.drafts.get(pid)
            name=(draft['first']+' '+draft['last']) if draft else (read_name(self.raw,off,32)+' '+read_name(self.raw,off+32,48)).strip()
            teams=[names.get(str(t),f'Đội ID {t}') for t in item.get('native_teams',[]) if t not in national]
            team=', '.join(teams) if teams else 'Chưa xác định CLB'
            if term and term not in search_text(name) and term not in str(pid) and term not in search_text(team):continue
            rows.append((search_text(name),pid,f'{name}  ·  {team}  ·  {pid}'))
        rows.sort();self.all_list.delete(0,'end');self.all_ids=[row[1] for row in rows]
        for _,_,label in rows:self.all_list.insert('end',label)

    def update_owned_fields(self):
        owned=self.profile is not None and self.current_pid in self.profile['Prf']['DrT']['Man']['LU']
        for field in self.current_fields:field.configure(state='normal' if owned else 'disabled')
        for widget in self.pst_widgets + [self.stat_headers[2]]:
            if owned: widget.grid()
            else: widget.grid_remove()
        self.copy_button.configure(state='normal' if owned else 'disabled')

    def form_values(self):
        values={k:self.vars[k].get() for k in ('first','last','nickname','avatar','country','height','foot','position','socks','body','face','hair','hair_color','beard','commentary','card_type','card_year')}
        values.update({k:[v.get() for v in self.statvars[i]] for i,k in enumerate(('base','current','boost'))})
        return values

    def record_draft(self, *_):
        if self.loading_form or self.current_pid is None or self.original_form is None:return
        values=self.form_values()
        if values == self.original_form:self.drafts.pop(self.current_pid,None)
        else:self.drafts[self.current_pid]=values
        self.update_pending()

    def selected(self,event=None):
        if not self.lst.curselection():return
        self.select_player(self.ids[self.lst.curselection()[0]])

    def selected_all(self,event=None):
        if self.all_list.curselection():self.select_player(self.all_ids[self.all_list.curselection()[0]])

    def select_player(self,pid):
        self.transfer_view.pack_forget()
        self.team_view.pack_forget();self.player_view.pack(fill='both',expand=True)
        off=self.offsets[pid]
        if pid==self.current_pid:return
        item=self.catalog['players'][str(pid)]
        p=next((x for x in self.profile['Prf']['PrPs']['PrPl'] if x['PID']==pid and 1 in x['PPt']),item['profile']); base=item['profile']['PSt']
        self.selected_group = p['PGP']
        country=struct.unpack_from('<H',self.raw,off+116)[0]
        foot = self.raw[off+151]
        position=self.raw[off+146]
        socks=self.raw[off+173] & 3
        body=body_type(struct.unpack_from('<I',self.raw,off+176)[0])
        face=struct.unpack_from('<H',self.raw,off+122)[0]
        hair=struct.unpack_from('<H',self.raw,off+118)[0]
        color=struct.unpack_from('<H',self.raw,off+120)[0]
        beard=self.raw[off+125]
        values={'first':read_name(self.raw,off,32),'last':read_name(self.raw,off+32,48),'nickname':read_name(self.raw,off+80,32),'avatar':'','country':f'{country} - {COUNTRIES[country]}' if country in COUNTRIES else str(country),'height':struct.unpack_from('<H',self.raw,off+142)[0],'foot':f'{foot} - {FEET[foot]}' if foot in FEET else str(foot),'position':f'{position} - {POSITIONS[position][0]}' if position in POSITIONS else str(position),'socks':f'{socks} - {SOCKS[socks]}','body':f'{body} - {BODY_TYPES[body]}','face':f'{face} - Mẫu {face}','hair':f'{hair} - Kiểu {hair}','hair_color':f'{color} - {HAIR_COLORS[color] if color < len(HAIR_COLORS) else "Mã hiện tại"}','beard':f'{beard} - {BEARD_STYLES[beard] if beard < len(BEARD_STYLES) else "Mã hiện tại"}'}
        source=self.commentary_aliases.get(pid)
        values['commentary']=next((name for name,voice_id in self.commentary_voices.items() if voice_id==source),commentary.DEFAULT)
        card_type=struct.unpack_from('<H',self.raw,off+186)[0];card_year=struct.unpack_from('<H',self.raw,off+174)[0]
        values['card_type']=f'{card_type} - {CARD_TYPES.get(card_type,"Kiểu hiện tại (chỉ giữ nguyên)")}'
        values['card_year']=str(card_year) if card_year else ''
        original={k:str(v) for k,v in values.items()}
        original.update({k:[str(v) for v in arr] for k,arr in zip(('base','current','boost'),(base,p['PSt'],p['FSt']))})
        self.current_pid=pid;self.original_form=original
        values=self.drafts.get(pid,original);self.loading_form=True
        owned=pid in self.profile['Prf']['DrT']['Man']['LU']
        self.title_player.config(text=f'{values["first"]} {values["last"]}  ·  ID {pid}' + ('' if owned else '  ·  Chưa thuộc đội'))
        for k in ('first','last','nickname','avatar','country','height','foot','position','socks','body','face','hair','hair_color','beard','commentary','card_type','card_year'):self.vars[k].set(values[k])
        self.card_type_changed()
        for j,key in enumerate(('base','current','boost')):
            for i,v in enumerate(values[key]):self.statvars[j][i].set(v)
        self.loading_form=False
        self.update_owned_fields()
        self.update_rating()
        self.draw_player_preview()

    def draw_player_preview(self, *_):
        if self.loading_form:return
        c=self.preview;c.delete('all')
        if self.current_pid is None:
            c.create_text(235,170,text='Chọn cầu thủ để xem trước',fill='white',font=('Segoe UI',12),width=300)
            return
        owned=self.current_pid in self.profile['Prf']['DrT']['Man']['LU']
        stats=self.statvars[1 if owned else 0]
        try: rating=str(calculate_rating([int(x.get()) for x in stats],self.selected_group,self.catalog)//100)
        except (ValueError, TypeError, KeyError, IndexError): rating='—'
        try: kind=int(self.vars['card_type'].get().split(' - ',1)[0])
        except ValueError: kind=0
        try: numeric_rating=int(rating)
        except ValueError: numeric_rating=0
        normal_style='legendary_gold' if numeric_rating >= 80 else 'rare' if numeric_rating >= 70 else 'common'
        style={0:normal_style,1:'classic',2:'toty2025',3:'modern_classic'}.get(kind,'modern_classic')
        c.create_rectangle(0,0,470,46,fill='#9b9b9b',outline='')
        c.create_text(16,23,text=(self.vars['first'].get()+' '+self.vars['last'].get()).strip().upper(),fill='white',font=('Segoe UI',18,'bold'),width=438,anchor='w')
        c.create_rectangle(0,290,470,340,fill='#505050',outline='')
        c.create_image(355,166,image=self.card_images[style][0])
        path=self.vars['avatar'].get()
        key=(self.current_pid,path)
        if key != self.preview_photo_key:
            self.preview_photo_key=key;self.preview_image=None
            try:
                from PIL import Image, ImageTk
                if path: source=path
                elif self.current_pid in self.photo_overrides: source=BytesIO(self.photo_overrides[self.current_pid] or b'')
                elif self.photo_pack:
                    slot=avatar_pack.image_slots(self.photo_pack,{self.current_pid},nested=True).get(self.current_pid)
                    if not slot: raise ValueError('Không có ảnh cầu thủ')
                    record,start,_=slot;size=struct.unpack_from('<I',self.photo_pack,record+4)[0]
                    source=BytesIO(self.photo_pack[start:start+size])
                else: raise ValueError('Không có ảnh cầu thủ')
                with Image.open(source) as img:
                    img=img.convert('RGBA');img.thumbnail((115,115),Image.Resampling.LANCZOS)
                    self.preview_image=ImageTk.PhotoImage(img)
            except (OSError, ValueError, tk.TclError): pass
        if self.preview_image: c.create_image(355,144,image=self.preview_image)
        else: c.create_text(355,144,text='Chưa có ảnh',fill='white',font=('Segoe UI',10))
        c.create_image(355,166,image=self.card_images[style][1])
        c.create_polygon(280,74,287,87,302,88,292,99,295,114,280,107,266,114,269,99,258,88,273,87,fill='#5ccf42',outline='#b7ed9d')
        c.create_text(280,96,text=rating,fill='white',font=('Segoe UI',15,'bold'))
        short=self.vars['nickname'].get().strip() or self.vars['last'].get().strip()
        c.create_text(355,210,text=short.upper(),fill='#14202b',font=('Segoe UI',12,'bold'),width=155)
        position=self.vars['position'].get().split(' - ',1)[-1].split(' · ',1)[0]
        country=self.vars['country'].get().split(' - ',1)[-1]
        c.create_text(355,231,text=f'{country}  ·  {position}',fill='#122538',font=('Segoe UI',8,'bold'),width=155)
        for i,(label,index) in enumerate((('SPE',2),('ACC',3),('STA',1),('STR',0),('CON',4),('PAS',5),('SHO',6),('TAC',7))):
            x=32+(i%4)*58;y=71+(i//4)*94
            try:
                number=int(stats[index].get())//10;value=str(number)
                color='#56c8c2' if number >= 90 else '#65cf52' if number >= 70 else '#f6be43' if number >= 60 else '#e45955'
            except ValueError: value='—';color='white'
            c.create_text(x,y,text=label,fill='white',font=('Segoe UI',11,'bold'))
            c.create_oval(x-24,y+13,x+24,y+61,fill='#090909',outline='')
            c.create_text(x,y+37,text=value,fill=color,font=('Segoe UI',17,'bold'))
        c.create_text(15,302,text='Chiều cao',fill='white',anchor='w',font=('Segoe UI',9))
        c.create_text(15,323,text=(self.vars['height'].get() or '—')+' cm',fill='white',anchor='w',font=('Segoe UI',14,'bold'))
        c.create_text(122,302,text='Chân thuận',fill='white',anchor='w',font=('Segoe UI',9))
        c.create_text(122,323,text=self.vars['foot'].get().split(' - ',1)[-1] or '—',fill='white',anchor='w',font=('Segoe UI',12,'bold'),width=110)
        c.create_text(455,323,text='Hiện tại' if owned else 'Gốc',fill='#dddddd',anchor='e',font=('Segoe UI',9))

    def choose_avatar(self):
        if self.current_pid is None:
            messagebox.showinfo('Chọn cầu thủ', 'Hãy chọn cầu thủ trước khi chọn ảnh.')
            return
        path = filedialog.askopenfilename(title='Chọn ảnh đại diện', filetypes=[('Ảnh', '*.png *.jpg *.jpeg *.webp'), ('Tất cả tệp', '*.*')])
        if path:
            try: prepare_avatar(path)
            except Exception as e:
                messagebox.showerror('Ảnh không hợp lệ', error_message(e)); return
            self.vars['avatar'].set(path)

    def card_type_changed(self, event=None):
        kind=int(self.vars['card_type'].get().split(' - ',1)[0])
        if kind==0:
            self.vars['card_year'].set('')
            self.card_year_field.configure(state='disabled')
        else:
            self.card_year_field.configure(state='normal')
            if not self.vars['card_year'].get().strip():self.vars['card_year'].set(str(datetime.date.today().year))

    def show_commentary_picker(self):
        window=tk.Toplevel(self);window.title('Tìm tên bình luận tiếng Anh');window.geometry('420x500')
        query=tk.StringVar();ttk.Entry(window,textvariable=query).pack(fill='x',padx=10,pady=8)
        choices=tk.Listbox(window,exportselection=False);choices.pack(fill='both',expand=True,padx=10)
        def refresh(*_):
            term=search_text(query.get());choices.delete(0,'end')
            for name in (commentary.DEFAULT,*self.commentary_voices):
                if term in search_text(name):choices.insert('end',name)
        def select(*_):
            if choices.curselection():
                self.vars['commentary'].set(choices.get(choices.curselection()[0]));window.destroy()
        query.trace_add('write',refresh);choices.bind('<Double-Button-1>',select)
        ttk.Button(window,text='Chọn',command=select).pack(pady=8);refresh()

    def draw_body_preview(self, *_):
        self.body_preview.delete('all')
        try: body = int(self.vars['body'].get().split(' - ', 1)[0]); width = (16, 12, 21)[body]
        except (ValueError, IndexError): return
        c = self.body_preview
        c.create_oval(42, 3, 56, 17, fill='#526b7c', outline='')
        c.create_polygon(49-width, 22, 49+width, 22, 59, 53, 39, 53, fill='#526b7c', outline='')
        c.create_line(49-width+2, 24, 49-width-4, 49, fill='#526b7c', width=6)
        c.create_line(49+width-2, 24, 49+width+4, 49, fill='#526b7c', width=6)
        c.create_line(44, 52, 42, 73, fill='#526b7c', width=7)
        c.create_line(54, 52, 56, 73, fill='#526b7c', width=7)
        c.create_text(49, 85, text='Minh họa', fill='#505050', font=('Segoe UI', 8))

    def show_face_gallery(self):
        window = tk.Toplevel(self)
        window.title('Ảnh đầu tham khảo từ game')
        ttk.Label(window, text='Ảnh của mục chỉnh huấn luyện viên. Chưa xác minh ảnh cùng số có khớp mã cầu thủ; mặt riêng có thể không đổi.', wraplength=760).grid(row=0, column=0, columnspan=7, padx=10, pady=8)
        window.face_images = []
        for number in range(13):
            try:
                picture = tk.PhotoImage(file=str(ROOT / 'images' / f'headtype{number}.png'))
                window.face_images.append(picture)
                button = ttk.Button(window, image=picture, text=f'Chọn mã {number}', compound='top', command=lambda n=number: (self.vars['face'].set(f'{n} - Mẫu {n}'), window.destroy()))
            except tk.TclError:
                button = ttk.Button(window, text=f'Chọn mã {number} (thiếu ảnh)', command=lambda n=number: (self.vars['face'].set(f'{n} - Mẫu {n}'), window.destroy()))
            button.grid(row=1 + number // 7, column=number % 7, padx=2, pady=2)

    def show_style_gallery(self, kind):
        is_hair = kind == 'hair'
        window = tk.Toplevel(self)
        window.title('Ảnh tham khảo kiểu tóc' if is_hair else 'Ảnh tham khảo kiểu râu')
        window.geometry('850x590')
        message = 'Ảnh trích từ mục chỉnh huấn luyện viên; chưa xác minh ảnh cùng số khớp kiểu cầu thủ. Kiểu 29 chưa có ảnh.' if is_hair else 'Ảnh trích từ mục chỉnh huấn luyện viên; ngoài mã 0, chưa xác minh ảnh và tên có khớp kiểu râu cầu thủ.'
        ttk.Label(window, text=message, wraplength=800).pack(fill='x', padx=10, pady=8)
        panel = ttk.Frame(window); panel.pack(fill='both', expand=True)
        canvas = tk.Canvas(panel, highlightthickness=0)
        scrollbar = ttk.Scrollbar(panel, orient='vertical', command=canvas.yview)
        scrollbar.pack(side='right', fill='y'); canvas.pack(side='left', fill='both', expand=True)
        canvas.configure(yscrollcommand=scrollbar.set)
        grid = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=grid, anchor='nw')
        grid.bind('<Configure>', lambda _:canvas.configure(scrollregion=canvas.bbox('all')))
        window.style_images = []
        for number in range(32 if is_hair else len(BEARD_STYLES)):
            label = f'{number} - Kiểu {number}' if is_hair else f'{number} - {BEARD_STYLES[number]}'
            def select(value=label):
                self.vars[kind].set(value)
                window.destroy()
            try:
                picture = tk.PhotoImage(file=str(ROOT / 'images' / f'{kind}{number}.png'))
                window.style_images.append(picture)
                button = ttk.Button(grid, image=picture, text=str(number), compound='top', command=select)
            except tk.TclError:
                button = ttk.Button(grid, text=f'{number}\nChưa có ảnh', command=select)
            button.grid(row=number // 8, column=number % 8, padx=2, pady=2, sticky='nsew')
            button.bind('<MouseWheel>', lambda e:canvas.yview_scroll(-int(e.delta / 120), 'units'))
        canvas.bind('<MouseWheel>', lambda e:canvas.yview_scroll(-int(e.delta / 120), 'units'))

    def show_country_picker(self):
        window = tk.Toplevel(self)
        window.title('Tìm quốc gia')
        window.geometry('440x500')
        query = tk.StringVar()
        search = ttk.Entry(window, textvariable=query)
        search.pack(fill='x', padx=10, pady=10)
        results = tk.Listbox(window, exportselection=False)
        results.pack(fill='both', expand=True, padx=10)
        def refresh(*_):
            value = search_text(query.get().strip())
            results.delete(0, 'end')
            for code, name in COUNTRIES.items():
                if value in search_text(name) or value in str(code):
                    results.insert('end', f'{code} - {name}')
        def choose(*_):
            selected = results.curselection()
            if selected:
                self.vars['country'].set(results.get(selected[0]))
                window.destroy()
        query.trace_add('write', refresh)
        results.bind('<Double-Button-1>', choose)
        results.bind('<Return>', choose)
        ttk.Button(window, text='Chọn quốc gia', command=choose).pack(pady=10)
        refresh()
        search.focus_set()

    def position_changed(self, *_):
        try:
            code=int(self.vars['position'].get().split(' - ',1)[0])
            self.selected_group=POSITIONS[code][1]
        except (ValueError, KeyError):
            self.selected_group=None
        self.update_rating()

    def update_rating(self, *_):
        if self.selected_group is None or self.catalog is None:
            return
        for group, field in ((0,'rating'), (1,'current_rating')):
            try:
                values = [int(v.get()) for v in self.statvars[group]]
                raw = calculate_rating(values, self.selected_group, self.catalog)
                self.vars[field].set(str(raw) if group == 0 else f'{raw // 100}  (thô: {raw})')
            except (ValueError, KeyError, IndexError):
                self.vars[field].set('—')

    def copy_base(self):
        if self.selected_group is None:
            return
        for source, target in zip(self.statvars[0], self.statvars[1]):
            target.set(source.get())

    def apply(self):
        if not (self.drafts or self.team_drafts or self.transfer_drafts):
            messagebox.showinfo('Chưa có thay đổi','Hãy chỉnh ít nhất một cầu thủ hoặc đội bóng trước khi áp dụng.');return
        edits=copy.deepcopy(self.drafts)
        team_edits=copy.deepcopy(self.team_drafts)
        team_blob=self.draft_team_blob;links_blob=self.draft_links_blob
        try:
            preview_profile,preview_catalog,_=prepare_batch(self.profile,self.catalog,self.raw,self.offsets,edits)
            if self.transfer_drafts:
                transfers.validate(preview_profile,preview_catalog,team_blob,links_blob,transfers.squad_capacity(preview_profile,self.config),[tid for tid,values in team_edits.items() if values.get('lineup')])
            paths={pid:values['avatar'] for pid,values in edits.items() if values['avatar']}
            images={pid:prepare_avatar(path) for pid,path in paths.items()}
        except Exception as e: messagebox.showerror('Dữ liệu không hợp lệ',error_message(e));return
        def work():
            serial=device()
            if serial!=self.serial:raise ValueError('Điện thoại đã thay đổi; hãy kết nối lại.')
            signing_tools()
            adb(serial,'shell','am','force-stop',PACKAGE)
            profile_bytes=read_private(serial,PROFILE); current_bytes=read_private(serial,'files/players.dat')
            if json.loads(profile_bytes)!=(self.loaded_profile or self.profile) or current_bytes!=zlib.compress(self.raw,9) and zlib.decompress(current_bytes)!=self.raw:
                raise ValueError('Dữ liệu trên điện thoại đã thay đổi. Hãy kết nối lại trước khi sửa.')
            apk=ensure_apk(serial)
            with zipfile.ZipFile(apk) as z:
                catalog=json.loads(z.read(CATALOG))
                native=z.read(commentary.LIBRARY)
                teams_catalog=json.loads(z.read(TEAMS))
                if team_edits and teams_catalog!=self.team_catalog:raise ValueError('Danh sách đội đã thay đổi. Hãy kết nối lại.')
                team_assets={}
                for tid,values in team_edits.items():
                    if 'name' in values:
                        key='assets/data/text.pak'
                        team_assets[key]=team_names.rename(team_assets.get(key) or z.read(key),tid,values['name'])
                        teams_catalog['names'][str(tid)]=values['name']
                    if 'abbreviation' in values:
                        key='assets/data/text.pak'
                        team_assets[key]=team_names.rename(team_assets.get(key) or z.read(key),tid,values['abbreviation'],abbreviated=True)
                    if 'logo' in values:
                        key='assets/data/fe.pak'
                        team_assets[key]=team_logo.replace(team_assets.get(key) or z.read(key),tid,BytesIO(values['logo']))
                if any('name' in v for v in team_edits.values()):
                    team_assets[TEAMS]=json.dumps(teams_catalog,ensure_ascii=False,separators=(',',':')).encode()
                abbreviations=team_names.abbreviations(team_assets.get('assets/data/text.pak') or z.read('assets/data/text.pak')) if any('abbreviation' in v for v in team_edits.values()) else self.team_abbreviations
                logos=team_logo.logo_textures(team_assets['assets/data/fe.pak']) if 'assets/data/fe.pak' in team_assets else self.team_logo_textures
                if images:
                    config=json.loads(z.read(CONFIG))
            old_teams=old_links=None
            if team_blob is not None:
                old_teams=read_private(serial,'files/teams.dat');old_links=read_private(serial,'files/teamplayerlinks.dat')
                if old_teams!=self.native_team_blob or old_links!=self.native_links_blob:
                    raise ValueError('Dữ liệu đội đã thay đổi. Hãy kết nối lại.')
            if catalog!=(self.loaded_catalog or self.catalog):raise ValueError('APK đã thay đổi. Hãy kết nối lại.')
            if native!=self.native_library:raise ValueError('Thư viện game đã thay đổi. Hãy kết nối lại.')
            aliases=dict(self.commentary_aliases)
            for pid,values in edits.items():
                choice=values.get('commentary',commentary.DEFAULT)
                if choice==commentary.DEFAULT:aliases.pop(pid,None)
                elif choice in self.commentary_voices:aliases[pid]=self.commentary_voices[choice]
                else:raise ValueError('Tên bình luận đã chọn không hợp lệ.')
            new_native=commentary.patch_library(native,aliases) if aliases!=self.commentary_aliases else None
            if self.transfer_drafts:
                new_native=owned_players_patch.patch_library(new_native if new_native is not None else native)
            new_profile,new_catalog,new_players=prepare_batch(self.profile,self.catalog,self.raw,self.offsets,edits)
            if self.transfer_drafts:
                transfers.validate(new_profile,new_catalog,team_blob,links_blob,transfers.squad_capacity(new_profile,self.config),[tid for tid,values in team_edits.items() if values.get('lineup')])
            config_assets=team_assets
            if self.transfer_drafts and team_blob is not None:
                config_assets[NATIVE_TEAMS]=team_blob;config_assets[TEAM_LINKS]=links_blob
            if new_profile.get(roster_sync.PENDING):
                with zipfile.ZipFile(apk) as source:
                    config_assets['classes5.dex']=roster_sync_patch.patch_dex(source.read('classes5.dex'))
            photo_paths={}
            if images:
                new_config,photo_paths=photo_override_plan(config,images,lambda path:private_path_available(serial,path))
                config_assets[CONFIG]=json.dumps(new_config,ensure_ascii=False,separators=(',',':')).encode()
            backup=ROOT/'backups'/datetime.datetime.now().strftime('%Y%m%d_%H%M%S_%f');backup.mkdir(parents=True)
            (backup/'profile.json').write_bytes(profile_bytes);(backup/'players.dat').write_bytes(current_bytes)
            if old_teams is not None:
                (backup/'teams.dat').write_bytes(old_teams);(backup/'teamplayerlinks.dat').write_bytes(old_links)
            shutil.copy2(apk,backup/'original.apk')
            signed=rebuild(apk,new_catalog,new_players,native_library=new_native,extra_assets=config_assets)
            written=[];installed=False
            try:
                for pid,path in photo_paths.items():
                    written.append(path)
                    write_private(serial,path,images[pid])
                adb(serial,'install','-r',str(signed));installed=True
                write_private(serial,PROFILE,json.dumps(new_profile,ensure_ascii=False,separators=(',',':')).encode())
                write_private(serial,'files/players.dat',new_players)
                if team_blob is not None:
                    write_private(serial,'files/teams.dat',team_blob)
                    write_private(serial,'files/teamplayerlinks.dat',links_blob)
            except Exception:
                if installed:
                    adb(serial,'install','-r',str(backup/'original.apk'))
                    write_private(serial,PROFILE,profile_bytes);write_private(serial,'files/players.dat',current_bytes)
                    if old_teams is not None:
                        write_private(serial,'files/teams.dat',old_teams);write_private(serial,'files/teamplayerlinks.dat',old_links)
                for path in written:adb(serial,'shell','run-as',PACKAGE,'rm','-f',path)
                raise
            shutil.copy2(signed,apk)
            adb(serial,'shell','monkey','-p',PACKAGE,'-c','android.intent.category.LAUNCHER','1')
            self.profile=new_profile; self.catalog=new_catalog; self.raw,self.offsets=parse_table(new_players)
            self.loaded_profile,self.loaded_catalog=new_profile,new_catalog
            self.photo_overrides.update(images);self.preview_photo_key=None
            self.commentary_aliases=aliases;self.native_library=new_native if new_native is not None else native
            self.team_catalog=teams_catalog;self.team_abbreviations=abbreviations;self.team_logo_textures=logos
            if team_blob is not None:
                self.native_team_blob=team_blob;self.native_links_blob=links_blob
                self.native_teams=team_data.read_tables(team_blob,links_blob)
            return f'Đã áp dụng {len(edits)} cầu thủ, {len(team_edits)} đội bóng và {len(self.transfer_drafts)} lượt chuyển nhượng. Bản sao lưu: {backup}'
        self.run(work, 'Đang sao lưu và áp dụng, vui lòng chờ…')


if __name__ == '__main__':
    App().mainloop()
