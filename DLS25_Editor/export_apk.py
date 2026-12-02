"""Export the installed game, optionally including its current offline profile."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import zipfile

import editor

TEMPLATE = 'assets/droicer/offline26/profile-template26.json'


def photo_assets(config, bundle, read_photo):
    bundle = copy.deepcopy(bundle)
    assets = {}
    filenames = [item['filename'] for item in bundle['data']]
    if len(set(filenames)) != len(filenames) or any(not re.fullmatch(r'[0-9]+_[0-9]+\.webp', name) for name in filenames):
        raise ValueError('Danh mục ảnh kèm APK không hợp lệ.')
    seen = set()
    for item in config['Common']['PlayerPhotos'].get('PhotoOverrides', []):
        pid, version = item['ID'], item['Version']
        if type(pid) is not int or not 0 <= pid < 65535 or type(version) is not int or not 1 <= version <= 2147483647 or pid in seen:
            raise ValueError('Invalid or duplicate photo override')
        seen.add(pid)
        filename = f'{pid}_{version}.webp'
        data = read_photo('files/' + filename)
        if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
            raise ValueError('Invalid WebP: ' + filename)
        asset = 'droicer/export-photos/' + filename
        assets['assets/' + asset] = data
        bundle['data'] = [entry for entry in bundle['data'] if entry['filename'] != filename]
        bundle['data'].append({'filename': filename, 'asset': asset,
                               'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    assets[editor.PHOTO_BUNDLE] = json.dumps(bundle, ensure_ascii=False, separators=(',', ':')).encode()
    return assets


def snapshot_assets(source, read_private, include_profile):
    seed = json.loads(source.read(TEMPLATE))
    replacements = {}
    tables = {asset: read_private('files/' + asset.rsplit('/', 1)[1])
              for asset in (editor.PLAYERS, editor.NATIVE_TEAMS, editor.TEAM_LINKS)}
    if include_profile:
        state = json.loads(read_private(editor.PROFILE))
        if not isinstance(state.get('metadata'), dict) or 'PrD' in state:
            raise ValueError('Hồ sơ game không thuộc định dạng offline được hỗ trợ.')
        _, offsets = editor.parse_table(tables[editor.PLAYERS])
        teams = editor.team_data.read_tables(tables[editor.NATIVE_TEAMS], tables[editor.TEAM_LINKS])
        if any(row['pid'] not in offsets for team in teams.values() for row in team['players']):
            raise ValueError('Bảng đội bóng tham chiếu cầu thủ không có trong dữ liệu.')
        lineup = state['Prf']['DrT']['Man']['LU']
        if not lineup or any(pid not in offsets for pid in lineup):
            raise ValueError('Đội hình sở hữu bị thiếu hoặc có ID không hợp lệ.')
        # Validate the exported save without changing the phone or silently repairing it.
        checked = copy.deepcopy(state)
        editor.roster_sync.synchronize(checked, state['Prf']['DrT']['Man'])
        state.pop('fresh_profile', None)
        state.pop('editor_roster_sync25', None)
        # Each receiving installation creates its own local session token.
        state['local_credentials'] = False
        state['metadata'].pop('Tok', None)
        for name, default in (('UId', 0), ('LId', ''), ('GPa', ''), ('TId', '')):
            state['metadata'][name] = default
        replacements[TEMPLATE] = json.dumps(state, ensure_ascii=False, separators=(',', ':')).encode()
        replacements.update(tables)
    else:
        profile = seed['PrD']['Prf']
        if not seed.get('fresh_profile') or profile['DrT']['Man']['LU'] or profile['PrPs']['PrPl'] or profile['Car']['Mai']['Ini']:
            raise ValueError('Source APK does not contain a clean new-player template')
        for asset, data in tables.items():
            if data != source.read(asset):
                raise ValueError('Private table differs from APK: ' + asset)
    config = json.loads(source.read(editor.CONFIG))
    bundle = json.loads(source.read(editor.PHOTO_BUNDLE))
    replacements.update(photo_assets(config, bundle, read_private))
    return replacements


def sign_and_verify(unsigned, output):
    align, signer, key, java = editor.signing_tools()
    editor.command([str(align), '-f', '-p', '4', str(unsigned), str(output)])
    env = dict(os.environ, JAVA_HOME=str(java))
    for arguments in (['sign', '--ks', str(key), '--ks-key-alias', 'androiddebugkey',
                       '--ks-pass', 'pass:android', '--key-pass', 'pass:android', str(output)],
                      ['verify', '--verbose', str(output)]):
        result = subprocess.run([str(signer), *arguments], env=env, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise RuntimeError('Không thể ký/kiểm tra APK: ' + result.stderr.decode(errors='replace'))
    editor.command([str(align), '-c', '-p', '4', str(output)])


def write_apk(apk, replacements, output):
    apk, output = Path(apk), Path(output)
    if output.exists() or output.resolve() == apk.resolve():
        raise ValueError('Hãy chọn tên APK mới; không ghi đè tệp đã có.')
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='dls25-export-', dir=output.parent) as directory:
        unsigned, signed = (Path(directory) / name for name in ('unsigned.apk', 'signed.apk'))
        pending = dict(replacements)
        with zipfile.ZipFile(apk) as source, zipfile.ZipFile(unsigned, 'w', allowZip64=True) as dest:
            for info in source.infolist():
                if info.filename.startswith('META-INF/') and info.filename.upper().endswith(('.RSA', '.DSA', '.EC', '.SF', 'MANIFEST.MF')):
                    continue
                if info.filename in pending:
                    dest.writestr(info, pending.pop(info.filename))
                else:
                    with source.open(info) as src, dest.open(info, 'w') as dst:
                        shutil.copyfileobj(src, dst)
            for name, data in pending.items():
                dest.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
        sign_and_verify(unsigned, signed)
        # The destination appears only after signing succeeds; never overwrite another export.
        created = False
        try:
            with output.open('xb') as dst, signed.open('rb') as src:
                created = True
                shutil.copyfileobj(src, dst)
        except Exception:
            if created:
                output.unlink()
            raise
    return output


def export(apk, private_data, output, include_profile=False):
    with zipfile.ZipFile(apk) as source, tarfile.open(private_data) as backup:
        def read_private(name):
            entry = backup.getmember(name)
            if not entry.isfile():
                raise ValueError('Tệp sao lưu không hợp lệ: ' + name)
            with backup.extractfile(entry) as stream:
                return stream.read()
        replacements = snapshot_assets(source, read_private, include_profile)
    return write_apk(apk, replacements, output)


def export_from_phone(serial, output):
    output = Path(output)
    if output.exists():
        raise ValueError('Hãy chọn tên APK mới; không ghi đè tệp đã có.')
    if editor.device() != serial:
        raise ValueError('Điện thoại đã thay đổi; hãy kết nối lại.')
    editor.signing_tools()
    apk = editor.ensure_apk(serial)
    editor.adb(serial, 'shell', 'am', 'force-stop', editor.PACKAGE)
    try:
        with zipfile.ZipFile(apk) as source:
            replacements = snapshot_assets(source, lambda name: editor.read_private(serial, name), True)
    finally:
        failed = sys.exc_info()[0] is not None
        try:
            editor.adb(serial, 'shell', 'monkey', '-p', editor.PACKAGE, '-c', 'android.intent.category.LAUNCHER', '1')
        except Exception:
            if not failed:
                raise
    return write_apk(apk, replacements, output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path, required=True)
    parser.add_argument('--private-data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--include-profile', action='store_true', help='Include current squad and offline progress for fresh installs')
    args = parser.parse_args()
    result = export(args.apk, args.private_data, args.output, args.include_profile)
    print('Exported:', result, flush=True)
    print('SHA256:', editor.sha(result), flush=True)
