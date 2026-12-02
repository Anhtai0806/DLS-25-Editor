import copy
import io
import json
from pathlib import Path
import shutil
import struct
import sys
import tarfile
import tempfile
import unittest
from unittest import mock
import zipfile
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import editor
import export_apk


class ExportApkTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.apk = self.root / 'original.apk'
        players = bytearray(12 + 18 * 200)
        struct.pack_into('<III', players, 0, 134300, 10, 18)
        for i in range(18): struct.pack_into('<H', players, 12 + i * 200 + 112, i + 1)
        teams, links = bytearray(12 + 456), bytearray(12 + 520)
        struct.pack_into('<III', teams, 0, 134300, 4, 1)
        struct.pack_into('<III', links, 0, 134300, 2, 1)
        struct.pack_into('<II', links, 12, 0, 18)
        for i in range(18): struct.pack_into('<BBHI', links, 20 + i * 8, i + 1, 0, int(i < 11), i + 1)
        self.state = {'version': 1, 'local_credentials': True,
            'metadata': {'Tok': {'TkS': 'phone-session'}, 'UId': 99, 'GPa': 'phone-id', 'LId': 'login', 'TId': 'token', 'Sys': {}},
            'local_seasons': {'division': 6}, 'completed_matches': 29,
            'Prf': {'Cur': {'Cr': 1234}, 'Car': {'Mai': {'Sea': 2, 'Mat': 31}},
                'DrT': {'TNL': 'Đội đã sửa', 'Man': {'LU': list(range(1, 19)), 'Ro': [2]*5, 'Frm': 0}},
                'PrPs': {'PrPl': [{'PID': i, 'PPt': [1], 'PGP': int(i != 1), 'PSt': [900]*10} for i in range(1, 19)]},
                'DSPls': {'DSPl': [{'PID': i} for i in range(1, 19)]}}}
        self.files = {editor.PROFILE: json.dumps(self.state).encode(), 'files/players.dat': zlib.compress(players),
                      'files/teams.dat': zlib.compress(teams), 'files/teamplayerlinks.dat': zlib.compress(links),
                      'files/2_1.webp': b'RIFF1234WEBPcustom-avatar'}
        self.config = {'Common': {'PlayerPhotos': {'PhotoOverrides': [{'ID': 2, 'Version': 1}]}}}
        self.bundle = {'data': [], 'packs': [{'identifier': 'Music', 'asset': 'music.pak'}]}
        self.seed = {'fresh_profile': True, 'PrD': {'Prf': {'DrT': {'Man': {'LU': []}}, 'PrPs': {'PrPl': []}, 'Car': {'Mai': {'Ini': False}}}}}
        self.make_apk()

    def make_apk(self):
        with zipfile.ZipFile(self.apk, 'w') as z:
            for asset in (editor.PLAYERS, editor.NATIVE_TEAMS, editor.TEAM_LINKS):
                z.writestr(asset, self.files['files/' + asset.rsplit('/', 1)[1]])
            for name, data in [(export_apk.TEMPLATE, self.seed), (editor.CONFIG, self.config), (editor.PHOTO_BUNDLE, self.bundle)]:
                z.writestr(name, json.dumps(data))
            for name, data in [('classes5.dex', b'allstar-and-roster-patches'), ('assets/data/fe.pak', b'edited-logo'),
                               ('assets/music.pak', b'full-game-resources'), ('META-INF/CERT.RSA', b'old-signature')]:
                z.writestr(name, data)

    def assets(self, full=True):
        with zipfile.ZipFile(self.apk) as z:
            return export_apk.snapshot_assets(z, self.files.__getitem__, full)

    def test_full_snapshot_preserves_squad_training_progress_and_latest_tables(self):
        # Private tables may be newer than the APK; export the actual phone data.
        raw = bytearray(zlib.decompress(self.files['files/players.dat']))
        raw[12] = 42
        self.files['files/players.dat'] = zlib.compress(raw)
        original = copy.deepcopy(self.state)
        assets = self.assets()
        state = json.loads(assets[export_apk.TEMPLATE])
        for field in ('Prf', 'local_seasons', 'completed_matches'):
            self.assertEqual(state[field], original[field])
        self.assertNotIn('fresh_profile', state)
        self.assertFalse(state['local_credentials'])
        self.assertNotIn('Tok', state['metadata'])
        self.assertEqual(state['metadata']['UId'], 0)
        self.assertEqual(state['metadata']['GPa'], '')
        self.assertEqual(assets[editor.PLAYERS], self.files['files/players.dat'])
        self.assertEqual(self.state, original)

    def test_reexport_replaces_registered_avatar_without_duplicates(self):
        self.bundle['data'] = [{'filename': '2_1.webp', 'asset': 'droicer/export-photos/2_1.webp'}]
        self.make_apk()
        assets = self.assets()
        bundle = json.loads(assets[editor.PHOTO_BUNDLE])
        self.assertEqual(len(bundle['data']), 1)
        self.assertEqual(assets['assets/' + bundle['data'][0]['asset']], self.files['files/2_1.webp'])
        self.assertEqual(bundle['packs'], self.bundle['packs'])

    def test_missing_photo_invalid_owned_card_and_bad_tables_are_rejected(self):
        del self.files['files/2_1.webp']
        with self.assertRaises(KeyError): self.assets()
        self.files['files/2_1.webp'] = b'not-webp'
        with self.assertRaisesRegex(ValueError, 'WebP'): self.assets()
        self.state['Prf']['PrPs']['PrPl'].pop()
        self.files[editor.PROFILE] = json.dumps(self.state).encode()
        with self.assertRaisesRegex(ValueError, 'khớp'): self.assets()
        self.files['files/players.dat'] = zlib.compress(b'invalid')
        with self.assertRaises(ValueError): self.assets()

    def test_export_keeps_game_patches_assets_and_previous_apk(self):
        before = self.apk.read_bytes()
        output = self.root / 'shared.apk'
        with mock.patch.object(export_apk, 'sign_and_verify', side_effect=shutil.copyfile):
            export_apk.write_apk(self.apk, self.assets(), output)
        with zipfile.ZipFile(output) as z:
            self.assertEqual(z.read('classes5.dex'), b'allstar-and-roster-patches')
            self.assertEqual(z.read('assets/data/fe.pak'), b'edited-logo')
            self.assertEqual(z.read('assets/music.pak'), b'full-game-resources')
            self.assertEqual(json.loads(z.read(export_apk.TEMPLATE))['Prf'], self.state['Prf'])
            self.assertNotIn('META-INF/CERT.RSA', z.namelist())
        self.assertEqual(self.apk.read_bytes(), before)
        with self.assertRaises(ValueError): export_apk.write_apk(self.apk, {}, output)
        self.assertEqual(list(self.root.glob('dls25-export-*')), [])

    def test_failed_signing_leaves_no_partial_export(self):
        output = self.root / 'failed.apk'
        with mock.patch.object(export_apk, 'sign_and_verify', side_effect=RuntimeError('sign failed')):
            with self.assertRaisesRegex(RuntimeError, 'sign failed'):
                export_apk.write_apk(self.apk, self.assets(), output)
        self.assertFalse(output.exists())
        self.assertEqual(list(self.root.glob('dls25-export-*')), [])

    def test_tar_cli_default_stays_fresh_and_full_mode_copies_profile(self):
        backup = self.root / 'private.tar'
        with tarfile.open(backup, 'w') as tar:
            for name, data in self.files.items():
                entry = tarfile.TarInfo(name); entry.size = len(data)
                tar.addfile(entry, io.BytesIO(data))
        with mock.patch.object(export_apk, 'sign_and_verify', side_effect=shutil.copyfile):
            for full in (False, True):
                output = self.root / f'export-{full}.apk'
                export_apk.export(self.apk, backup, output, full)
                with zipfile.ZipFile(output) as z:
                    seed = json.loads(z.read(export_apk.TEMPLATE))
                    self.assertEqual(seed['Prf'] if full else seed, self.state['Prf'] if full else self.seed)

    def test_phone_snapshot_restarts_game_even_if_read_fails(self):
        for fails in (False, True):
            with self.subTest(fails=fails), mock.patch.object(editor, 'device', return_value='phone'), \
                 mock.patch.object(editor, 'signing_tools'), mock.patch.object(editor, 'ensure_apk', return_value=self.apk), \
                 mock.patch.object(editor, 'adb') as adb, mock.patch.object(export_apk, 'write_apk') as write, \
                 mock.patch.object(editor, 'read_private', side_effect=RuntimeError('read failed') if fails else lambda s,n:self.files[n]):
                if fails:
                    with self.assertRaisesRegex(RuntimeError, 'read failed'):
                        export_apk.export_from_phone('phone', self.root / 'out.apk')
                    write.assert_not_called()
                else:
                    export_apk.export_from_phone('phone', self.root / 'out.apk')
                    self.assertEqual(json.loads(write.call_args.args[1][export_apk.TEMPLATE])['Prf'], self.state['Prf'])
                self.assertEqual(adb.call_args_list[0].args[1:4], ('shell', 'am', 'force-stop'))
                self.assertEqual(adb.call_args_list[-1].args[1:3], ('shell', 'monkey'))

    def test_export_tab_guards_drafts_and_starts_background_export(self):
        app = editor.App()
        self.addCleanup(app.destroy)
        self.assertIn('Xuất APK', [app.tabs.tab(tab, 'text') for tab in app.tabs.tabs()])
        with mock.patch.object(editor.messagebox, 'showinfo'), mock.patch.object(editor.filedialog, 'asksaveasfilename') as dialog, \
             mock.patch.object(app, 'run') as run, mock.patch.object(export_apk, 'export_from_phone', return_value=self.root / 'out.apk') as export:
            app.export_game(); dialog.assert_not_called()
            app.serial = 'phone'; app.profile = {}
            for field in ('drafts', 'team_drafts', 'transfer_drafts'):
                collection = getattr(app, field)
                if isinstance(collection, list): collection.append({})
                else: collection[1] = {}
                app.export_game(); dialog.assert_not_called()
                collection.clear()
            dialog.return_value = ''
            app.export_game(); run.assert_not_called()
            dialog.return_value = str(self.root / 'out.apk')
            app.export_game()
            self.assertTrue(run.call_args.args[0]().startswith('Đã xuất APK'))
            export.assert_called_once_with('phone', self.root / 'out.apk')


if __name__ == '__main__':
    unittest.main()
