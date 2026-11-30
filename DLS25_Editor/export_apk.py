"""Export a fresh-install game APK from a backed-up APK and private-data tar."""
import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import zipfile

import editor


def photo_assets(config, bundle, read_photo):
    bundle = copy.deepcopy(bundle)
    assets = {}
    filenames = {item['filename'] for item in bundle['data']}
    seen = set()
    for item in config['Common']['PlayerPhotos'].get('PhotoOverrides', []):
        pid, version = item['ID'], item['Version']
        if type(pid) is not int or not 0 <= pid < 65535 or type(version) is not int or not 1 <= version <= 2147483647 or pid in seen:
            raise ValueError('Invalid or duplicate photo override')
        seen.add(pid)
        filename = f'{pid}_{version}.webp'
        if filename in filenames:
            raise ValueError('Photo already registered as bundled data')
        data = read_photo('files/' + filename)
        if data[:4] != b'RIFF' or data[8:12] != b'WEBP':
            raise ValueError('Invalid WebP: ' + filename)
        asset = 'droicer/export-photos/' + filename
        assets['assets/' + asset] = data
        bundle['data'].append({'filename': filename, 'asset': asset,
                               'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()})
    assets[editor.PHOTO_BUNDLE] = json.dumps(bundle, ensure_ascii=False, separators=(',', ':')).encode()
    return assets


def export(apk, private_data, output):
    if output.exists() or output.resolve() == apk.resolve():
        raise ValueError('Output must be a new APK path')
    with zipfile.ZipFile(apk) as source, tarfile.open(private_data) as backup:
        def read_private(name):
            with backup.extractfile(name) as stream:
                return stream.read()
        seed = json.loads(source.read('assets/droicer/offline26/profile-template26.json'))
        profile = seed['PrD']['Prf']
        if not seed.get('fresh_profile') or profile['DrT']['Man']['LU'] or profile['PrPs']['PrPl'] or profile['Car']['Mai']['Ini']:
            raise ValueError('Source APK does not contain a clean new-player template')
        for asset in (editor.PLAYERS, editor.NATIVE_TEAMS, editor.TEAM_LINKS):
            if read_private('files/' + asset.rsplit('/', 1)[1]) != source.read(asset):
                raise ValueError('Private table differs from APK: ' + asset)
        config = json.loads(source.read(editor.CONFIG))
        bundle = json.loads(source.read(editor.PHOTO_BUNDLE))
        # A save must never be installed as bundled data in a public APK.
        if any(not re.fullmatch(r'[0-9]+_[0-9]+\.webp', item['filename']) for item in bundle['data']):
            raise ValueError('Unexpected bundled private data; inspect before exporting')
        replacements = photo_assets(config, bundle, read_private)
        output.parent.mkdir(parents=True, exist_ok=True)
        unsigned = output.with_suffix('.unsigned.apk')
        if unsigned.exists():
            raise ValueError('Temporary APK already exists')
        with zipfile.ZipFile(unsigned, 'w', allowZip64=True) as dest:
            for info in source.infolist():
                if info.filename.startswith('META-INF/') and info.filename.upper().endswith(('.RSA', '.DSA', '.EC', '.SF', 'MANIFEST.MF')):
                    continue
                if info.filename in replacements:
                    dest.writestr(info, replacements.pop(info.filename))
                else:
                    with source.open(info) as src, dest.open(info, 'w') as dst:
                        shutil.copyfileobj(src, dst)
            for name, data in replacements.items():
                dest.writestr(name, data, compress_type=zipfile.ZIP_DEFLATED)
    runtime = editor.ROOT / 'runtime'
    sdk = runtime / 'build-tools' if runtime.exists() else Path(os.environ['LOCALAPPDATA']) / 'Android/Sdk/build-tools/36.0.0'
    java = runtime / 'jbr' if runtime.exists() else Path('C:/Program Files/Android/Android Studio/jbr')
    editor.command([str(sdk / 'zipalign.exe'), '-f', '-p', '4', str(unsigned), str(output)])
    env = dict(os.environ, JAVA_HOME=str(java))
    signer = str(sdk / 'apksigner.bat')
    subprocess.run([signer, 'sign', '--ks', str(Path.home() / '.android/debug.keystore'),
                    '--ks-key-alias', 'androiddebugkey', '--ks-pass', 'pass:android',
                    '--key-pass', 'pass:android', str(output)], env=env, check=True)
    subprocess.run([signer, 'verify', '--verbose', str(output)], env=env, check=True)
    editor.command([str(sdk / 'zipalign.exe'), '-c', '-p', '4', str(output)])
    unsigned.unlink()
    print('Exported:', output, flush=True)
    print('SHA256:', editor.sha(output), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apk', type=Path, required=True)
    parser.add_argument('--private-data', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    export(args.apk, args.private_data, args.output)
