"""Build the checked DLS25 roster guard from the current APK's classes5.dex."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile


def replace_once(path, before, after):
    source = path.read_text(encoding='utf-8')
    if source.count(before) != 1:
        raise ValueError('Unsupported method layout: ' + str(path))
    path.write_text(source.replace(before, after), encoding='utf-8')


def build(apk, apktool, sdk, java, output):
    source = Path(__file__).resolve().parents[1] / 'DLS25_Editor' / 'vendor' / 'roster_sync' / 'RosterSync25.java'
    allstar = source.with_name('AllstarLineup25.java')
    android = sdk / 'platforms/android-36/android.jar'
    d8 = sdk / 'build-tools/36.0.0/lib/d8.jar'
    executable = java / 'bin/java.exe'
    def run(*args): subprocess.run([str(a) for a in args], check=True)
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        with zipfile.ZipFile(apk) as archive:
            original = archive.read('classes5.dex')
            manifest = archive.read('AndroidManifest.xml')
        with zipfile.ZipFile(work / 'input.apk', 'w') as archive:
            archive.writestr('classes.dex', original)
            archive.writestr('AndroidManifest.xml', manifest)
        run(executable, '-jar', apktool, 'd', '-f', '-r', '-o', work / 'decoded', work / 'input.apk')
        classes, helper, test = (work / name for name in ('classes', 'helper', 'test'))
        for folder in (classes, helper, test): folder.mkdir()
        run(java / 'bin/javac.exe', '-source', '8', '-target', '8', '-cp', android, '-d', classes,
            source, allstar, Path(__file__).with_name('RosterSync25Test.java'),
            Path(__file__).with_name('AllstarLineup25Test.java'))
        helper_class = classes / 'com/firsttouchgames/dls7/RosterSync25.class'
        allstar_class = helper_class.with_name('AllstarLineup25.class')
        run(executable, '-cp', d8, 'com.android.tools.r8.D8', '--min-api', '27', '--lib', android,
            '--output', helper, helper_class, allstar_class)
        run(executable, '-cp', d8, 'com.android.tools.r8.D8', '--min-api', '27', '--lib', android,
            '--output', test, helper_class, allstar_class, classes / 'com/firsttouchgames/dls7/RosterSync25Test.class',
            classes / 'com/firsttouchgames/dls7/AllstarLineup25Test.class')
        with zipfile.ZipFile(work / 'helper.apk', 'w') as archive:
            archive.writestr('classes.dex', (helper / 'classes.dex').read_bytes())
            archive.writestr('AndroidManifest.xml', manifest)
        run(executable, '-jar', apktool, 'd', '-f', '-r', '-o', work / 'helper-decoded', work / 'helper.apk')
        package = Path('smali/com/firsttouchgames/dls7')
        shutil.copy2(work / 'helper-decoded' / package / 'RosterSync25.smali', work / 'decoded' / package)
        shutil.copy2(work / 'helper-decoded' / package / 'AllstarLineup25.smali', work / 'decoded' / package)
        provider = work / 'decoded' / package / 'OfflineProvider25.smali'
        before = '    :cond_0\n    const-string v0, "ProfileStateAfter"'
        after = '''    :cond_0
    iget-object v2, p0, Lcom/firsttouchgames/dls7/OfflineProvider25;->game:Lcom/firsttouchgames/dls7/OfflineGame26;
    invoke-virtual {v2}, Lcom/firsttouchgames/dls7/OfflineGame26;->snapshot()Lorg/json/JSONObject;
    move-result-object v2
    invoke-static {v2, p1}, Lcom/firsttouchgames/dls7/RosterSync25;->filter(Lorg/json/JSONObject;Lorg/json/JSONObject;)V
    const-string v0, "ProfileStateAfter"'''
        replace_once(provider, before, after)
        before = '    invoke-virtual {p2, v0, v7}, Lcom/firsttouchgames/dls7/OfflineGame26;->prepare(Ljava/lang/String;Lorg/json/JSONObject;)Lcom/firsttouchgames/dls7/OfflineGame26$Prepared;\n\n    move-result-object p2'
        after = before + '''
    iget-object v0, p2, Lcom/firsttouchgames/dls7/OfflineGame26$Prepared;->state:Lorg/json/JSONObject;
    iget-object v1, p2, Lcom/firsttouchgames/dls7/OfflineGame26$Prepared;->response:Lorg/json/JSONObject;
    invoke-static {v0, p1, v1}, Lcom/firsttouchgames/dls7/RosterSync25;->acknowledge(Lorg/json/JSONObject;Ljava/lang/String;Lorg/json/JSONObject;)V'''
        replace_once(provider, before, after)
        game = work / 'decoded' / package / 'OfflineGame26.smali'
        before = '    :cond_f\n    invoke-virtual {v2, v5}, Lorg/json/JSONObject;->remove(Ljava/lang/String;)Ljava/lang/Object;\n\n    goto :goto_c'
        after = '    :cond_f\n    invoke-static {v2}, Lcom/firsttouchgames/dls7/RosterSync25;->rejectManager(Lorg/json/JSONObject;)V\n\n    goto :goto_c'
        replace_once(game, before, after)
        # Run after pending client edits and season progression, before serializing PrD.
        for register in ('p1', 'v11'):
            before = f'    invoke-static {{{register}}}, Lcom/firsttouchgames/dls7/OfflineRecruitment26;->syncRosterRegistry(Lorg/json/JSONObject;)V'
            receiver = 'p0' if register == 'p1' else 'v0'
            move = '' if register == 'p1' else '\n    move-object/from16 v0, p0'
            replace_once(game, before, before + move + f'\n    invoke-direct {{{receiver}, {register}}}, Lcom/firsttouchgames/dls7/OfflineGame26;->refreshAllstar25(Lorg/json/JSONObject;)V')
        with game.open('a', encoding='utf-8') as stream:
            stream.write('''
.method private refreshAllstar25(Lorg/json/JSONObject;)V
    .locals 1
    iget-object v0, p0, Lcom/firsttouchgames/dls7/OfflineGame26;->catalog:Lorg/json/JSONObject;
    invoke-static {p1, v0}, Lcom/firsttouchgames/dls7/AllstarLineup25;->refresh(Lorg/json/JSONObject;Lorg/json/JSONObject;)V
    return-void
.end method
''')
        run(executable, '-jar', apktool, 'b', work / 'decoded', '-o', work / 'patched.apk')
        with zipfile.ZipFile(work / 'patched.apk') as archive: patched = archive.read('classes.dex')
        output.mkdir(parents=True, exist_ok=True)
        (output / 'classes5.dex').write_bytes(patched)
        shutil.copy2(test / 'classes.dex', output / 'test.dex')
        (output / 'version.json').write_text(json.dumps({'original': hashlib.sha256(original).hexdigest(),
                                                       'patched': hashlib.sha256(patched).hexdigest()}, indent=2))
        print('Built roster guard and Android self-check at', output)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('apk', 'apktool', 'sdk', 'java', 'output'): parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    build(args.apk, args.apktool, args.sdk, args.java, args.output)
