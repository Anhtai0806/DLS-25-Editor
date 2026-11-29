import copy
import struct
import unittest
from unittest import mock
import tempfile
from pathlib import Path
import zlib

import editor


def fixtures():
    raw = bytearray(12 + 2 * 200)
    struct.pack_into('<III', raw, 0, 134300, 10, 2)
    players = []
    catalog = {'rating_bias': 0, 'rating_weights': [[10000] * 10, [10000] * 10], 'players': {}}
    for i, pid in enumerate((101, 102)):
        off = 12 + i * 200
        editor.set_name(raw, off, 32, 'Test')
        editor.set_name(raw, off + 32, 48, f'Player{pid}')
        struct.pack_into('<H', raw, off + 112, pid)
        struct.pack_into('<H', raw, off + 142, 180)
        raw[off + 146] = raw[off + 147] = 19
        raw[off + 151] = 1
        base = [500] * 10
        for index, stat in enumerate(editor.NATIVE_ORDER):
            struct.pack_into('<H', raw, off + 152 + index * 2, base[stat])
        player = {'PID': pid, 'PPt': [1], 'PGP': 3, 'PSt': base[:], 'FSt': [0] * 10, 'IRa': 5000}
        players.append(player)
        catalog['players'][str(pid)] = {'name': f'Test Player{pid}', 'foot': 1, 'position': 19, 'position_group': 3, 'rating': 50, 'profile': copy.deepcopy(player)}
    profile = {'Prf': {'DrT': {'Man': {'LU': [101, 102]}}, 'PrPs': {'PrPl': players}}}
    table, offsets = editor.parse_table(zlib.compress(raw))
    return profile, catalog, table, offsets


def form(pid):
    return {'first':'Test', 'last':f'Player{pid}', 'nickname':'', 'avatar':'', 'country':'0', 'height':'180', 'foot':'1 - Phải', 'position':'19 - CF', 'socks':'0 - Dài', 'body':'0 - Bình thường', 'face':'0 - Mẫu 0', 'hair':'0 - Kiểu 0', 'hair_color':'0 - Đen', 'beard':'0 - Không râu', 'base':['500']*10, 'current':['500']*10, 'boost':['0']*10}


class EditorTests(unittest.TestCase):
    def test_team_picker_only_shows_applicable_formations(self):
        app=editor.App();app.withdraw()
        try:
            app.profile,app.catalog,app.raw,app.offsets=fixtures()
            app.team_catalog={'names':{'42':'Test Club'}}
            players=[{'pid':100+i,'slot':i,'shirt':i+1,'flags':1} for i in range(11)]
            app.native_teams={42:{'formation':27,'players':players},43:{'formation':3,'players':players},44:{'formation':20,'players':[]},45:{'formation':2,'players':[dict(p,slot=0) for p in players]}}
            app.fill_teams()
            values=app.formation_picker['values']
            self.assertEqual(tuple(values),('3 - 4-2-3-1','27 - 4-5-1'))
            app.team_list.selection_set(app.team_ids.index(42));app.selected_team()
            self.assertIn('4-5-1',app.team_details.get())
            self.assertTrue(app.team_formation.get().startswith('27 - 4-5-1'))
            app.team_list.selection_clear(0,'end');app.team_list.selection_set(app.team_ids.index(44));app.selected_team()
            self.assertFalse(app.formation_picker['values'])
            self.assertEqual(app.team_formation.get(),'')
        finally:
            app.update_idletasks();app.destroy()

    def test_formation_and_lineup_only_stage_tables(self):
        from test_team_data import TeamDataTests
        app=editor.App();app.withdraw()
        try:
            app.profile,app.catalog,app.raw,app.offsets=fixtures()
            teams,links=TeamDataTests().tables()
            struct.pack_into('<II',links,12,42,12)
            for i in range(12):
                struct.pack_into('<BBHI',links,20+8*i,i+1,0 if i in (0,11) else i,int(i<11),100+i)
            app.native_team_blob=zlib.compress(teams);app.native_links_blob=zlib.compress(links)
            app.native_teams=editor.team_data.read_tables(app.native_team_blob,app.native_links_blob)
            app.team_catalog={'names':{'42':'Team'}};app.fill_teams();app.team_list.selection_set(0)
            app.team_player_ids=list(range(100,112));app.team_players.insert('end',*map(str,range(12)))
            app.team_players.selection_set(0);app.team_players.selection_set(11)
            with mock.patch.object(editor,'adb') as adb, mock.patch.object(editor,'write_private') as write:
                app.swap_team_players()
                self.assertEqual(app.native_teams[42]['players'][0]['pid'],111)
                self.assertEqual(editor.team_data.read_tables(app.native_team_blob,app.native_links_blob)[42]['players'][0]['pid'],100)
                staged=app.draft_links_blob
                with mock.patch.object(editor.team_data,'change_formation',return_value=(app.native_team_blob,staged)) as formation:
                    app.team_formation.set('3 - Test');app.change_team_formation()
                self.assertEqual(formation.call_args.args[1],staged)
                adb.assert_not_called();write.assert_not_called()
                self.assertIn(42,app.team_drafts)
        finally:
            app.update_idletasks();app.destroy()

    def test_team_edits_stay_in_drafts_when_switching_teams(self):
        from PIL import Image
        app=editor.App();app.withdraw()
        try:
            app.profile,app.catalog,app.raw,app.offsets=fixtures()
            app.team_catalog={'names':{'42':'First','43':'Second'}}
            app.fill_teams();app.team_list.selection_set(app.team_ids.index(42))
            with tempfile.TemporaryDirectory() as directory, mock.patch.object(editor,'adb') as adb, mock.patch.object(editor,'device') as device:
                path=Path(directory)/'logo.png';Image.new('RGBA',(16,16),'blue').save(path)
                with mock.patch.object(editor.simpledialog,'askstring',return_value='New First'):
                    app.rename_team()
                app.team_list.selection_clear(0,'end');app.team_list.selection_set(app.team_ids.index(43))
                with mock.patch.object(editor.filedialog,'askopenfilename',return_value=str(path)), mock.patch.object(app,'run',side_effect=lambda fn:fn()):
                    app.change_team_logo()
                app.update()
                path.unlink()
                device.assert_not_called();adb.assert_not_called()
                self.assertEqual(app.team_drafts[42]['name'],'New First')
                self.assertTrue(app.team_drafts[43]['logo'].startswith(b'\x89PNG'))
                self.assertEqual(app.team_catalog['names']['42'],'First')
                self.assertIn('2 đội',app.pending_label.get())
                app.team_list.selection_clear(0,'end');app.team_list.selection_set(app.team_ids.index(42));app.selected_team()
                self.assertEqual(app.team_title.cget('text'),'New First')
        finally:
            app.update_idletasks();app.destroy()

    def test_batch_saves_multiple_teams_and_players_in_one_install(self):
        import json,zipfile
        from test_team_names import fixture as text_fixture
        app=editor.App();app.withdraw()
        try:
            app.profile,app.catalog,app.raw,app.offsets=fixtures()
            app.serial='test';app.native_library=b'native'
            app.team_catalog={'names':{'72':'First','76':'Second'}}
            app.team_drafts={72:{'name':'A'},76:{'name':'B'}}
            app.drafts={101:form(101)};app.drafts[101]['first']='Changed'
            with tempfile.TemporaryDirectory() as directory:
                root=Path(directory);apk=root/'original.apk';signed=root/'signed.apk'
                with zipfile.ZipFile(apk,'w') as z:
                    for key,value in {editor.CATALOG:json.dumps(app.catalog).encode(),editor.TEAMS:json.dumps(app.team_catalog).encode(),editor.commentary.LIBRARY:b'native','assets/data/text.pak':text_fixture()}.items():z.writestr(key,value)
                signed.write_bytes(b'signed')
                private={editor.PROFILE:json.dumps(app.profile).encode(),'files/players.dat':zlib.compress(app.raw,9)}
                with mock.patch.object(editor,'ROOT',root), mock.patch.object(editor,'device',return_value='test'), mock.patch.object(editor,'ensure_apk',return_value=apk), mock.patch.object(editor,'read_private',side_effect=lambda s,p:private[p]), mock.patch.object(editor,'write_private') as write, mock.patch.object(editor,'adb') as adb, mock.patch.object(editor,'rebuild',return_value=signed) as rebuild, mock.patch.object(app,'run',side_effect=lambda fn:fn()):
                    app.apply()
                self.assertEqual(rebuild.call_count,1)
                self.assertEqual(len([c for c in adb.call_args_list if c.args[1:3]==('install','-r')]),1)
                assets=rebuild.call_args.kwargs['extra_assets']
                self.assertEqual(json.loads(assets[editor.TEAMS])['names'],{'72':'A','76':'B'})
                self.assertEqual(editor.read_name(app.raw,app.offsets[101],32),'Changed')
                self.assertEqual(app.team_catalog['names'],{'72':'A','76':'B'})
                self.assertEqual(len(list((root/'backups').glob('*/original.apk'))),1)
        finally:
            app.update_idletasks();app.destroy()

    def test_team_selection_shows_team_and_player_selection_switches_back(self):
        app = editor.App()
        try:
            app.profile, app.catalog, app.raw, app.offsets = fixtures()
            app.team_catalog = {'names': {'42': 'Test Club'}}
            app.native_teams = {42: {'formation': 3, 'players': [{'pid': 101, 'shirt': 7, 'slot': 19, 'flags': 1}]}}
            app.fill_teams(); app.team_list.selection_set(app.team_ids.index(42)); app.selected_team()
            self.assertEqual(app.team_view.winfo_manager(), 'pack')
            self.assertEqual(app.player_view.winfo_manager(), '')
            self.assertIn('Test Club', app.team_title.cget('text'))
            self.assertIn('Player101', app.team_players.get(0))
            self.assertEqual(app.lineup_window.state(), 'withdrawn')
            app.team_players.selection_set(0); app.selected_team_player()
            self.assertEqual(app.team_view.winfo_manager(), '')
            self.assertEqual(app.player_view.winfo_manager(), 'pack')
        finally:
            app.destroy()

    def test_player_preview_tracks_edits_and_selected_photo(self):
        from PIL import Image
        app = editor.App()
        app.withdraw()
        try:
            app.profile, app.catalog, app.raw, app.offsets = fixtures()
            app.select_player(101)
            app.vars['first'].set('Alex')
            app.statvars[1][2].set('900')
            labels = [app.preview.itemcget(item, 'text') for item in app.preview.find_all() if app.preview.type(item) == 'text']
            self.assertIn('ALEX PLAYER101', labels)
            self.assertIn('90', labels)
            app.vars['card_type'].set('3 - Special')
            image_items = [item for item in app.preview.find_all() if app.preview.type(item) == 'image']
            self.assertEqual(app.preview.itemcget(image_items[0], 'image'), str(app.card_images['modern_classic'][0]))
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'player.png'
                Image.new('RGB', (80, 80), 'red').save(path)
                app.vars['avatar'].set(str(path))
                self.assertIsNotNone(app.preview_image)
        finally:
            app.destroy()

    def test_mouse_wheel_scrolls_form_without_changing_comboboxes(self):
        app = editor.App()
        try:
            app.update()
            combos = [widget for widget, _ in app.edit_widgets if isinstance(widget, editor.ttk.Combobox) and widget is not app.formation_picker]
            self.assertTrue(combos)
            for combo in combos:
                parent=combo
                while parent.master is not app.form_tabs:
                    parent=parent.master
                app.form_tabs.select(parent)
                app.update()
                combo.configure(values=('First', 'Second'))
                combo.current(0)
                combo.event_generate('<MouseWheel>', delta=-120)
                app.update()
                self.assertEqual(combo.get(), 'First')
        finally:
            app.destroy()

    def test_mouse_wheel_does_not_change_team_formation(self):
        app = editor.App()
        try:
            app.player_view.pack_forget(); app.team_view.pack(fill='both', expand=True)
            app.formation_picker.configure(values=('First', 'Second'))
            app.formation_picker.current(0); app.update()
            app.formation_picker.event_generate('<MouseWheel>', delta=-120); app.update()
            self.assertEqual(app.formation_picker.get(), 'First')
        finally:
            app.destroy()

    def test_edit_unowned_catalog_player_and_market_copy(self):
        profile, catalog, raw, offsets = fixtures()
        profile['Prf']['DrT']['Man']['LU'].remove(102)
        market = profile['Prf']['PrPs']['PrPl'][1]
        market['PPt'] = [4]
        values = form(102)
        values['first'] = 'New'
        values['base'][0] = '600'
        changed, updated, blob = editor.prepare(profile, catalog, raw, offsets, 102, values)
        self.assertEqual(updated['players']['102']['name'], 'New Player102')
        self.assertEqual(updated['players']['102']['profile']['PSt'][0], 600)
        self.assertEqual(changed['Prf']['PrPs']['PrPl'][1]['PSt'][0], 600)
        self.assertEqual(changed['Prf']['PrPs']['PrPl'][1]['PPt'], [4])
        self.assertNotIn(102, changed['Prf']['DrT']['Man']['LU'])
        self.assertEqual(editor.read_name(editor.parse_table(blob)[0], offsets[102], 32), 'New')
        self.assertEqual(profile['Prf']['PrPs']['PrPl'][1]['PSt'][0], 500)

    def test_unowned_recovery_copy_is_preserved(self):
        profile, catalog, raw, offsets = fixtures()
        profile['Prf']['DrT']['Man']['LU'].remove(102)
        profile['Prf']['PrPs']['PrPl'][1]['PPt'] = [0, 4]
        values = form(102); values['base'][0] = '600'
        changed, _, _ = editor.prepare(profile, catalog, raw, offsets, 102, values)
        self.assertEqual(changed['Prf']['PrPs']['PrPl'][1]['PSt'][0], 500)

    def test_photo_overrides_preserve_existing_and_avoid_files(self):
        config = {'Common': {'PlayerPhotos': {'Enabled': True, 'DisabledPlayers': [], 'PhotoOverrides': [
            {'ID': 101, 'Version': 1}, {'ID': 300, 'Version': 4}
        ]}}}
        new_config, paths = editor.photo_override_plan(config, {101, 102}, lambda path: path != 'files/101_2.webp')
        self.assertEqual(paths, {101: 'files/101_3.webp', 102: 'files/102_1.webp'})
        self.assertEqual(new_config['Common']['PlayerPhotos']['PhotoOverrides'], [
            {'ID': 101, 'Version': 3}, {'ID': 300, 'Version': 4}, {'ID': 102, 'Version': 1}
        ])
        self.assertEqual(config['Common']['PlayerPhotos']['PhotoOverrides'][0]['Version'], 1)
        with self.assertRaises(ValueError):
            editor.photo_override_plan(config, {101}, lambda _: False)
        broken = copy.deepcopy(config)
        broken['Common']['PlayerPhotos']['PhotoOverrides'].append({'ID': 101, 'Version': 2})
        with self.assertRaises(ValueError):
            editor.photo_override_plan(broken, {102}, lambda _: True)

    def test_special_card_types_year_and_other_flags(self):
        profile, catalog, raw, offsets = fixtures()
        off = offsets[101]
        struct.pack_into('<I', raw, off + 176, 0x440)
        for kind, flag in ((1, 0x800), (2, 0x8000), (3, 0x10000)):
            values = form(101); values.update(card_type=f'{kind} - test', card_year='2026')
            changed_profile, changed_catalog, blob = editor.prepare(profile, catalog, raw, offsets, 101, values)
            changed, _ = editor.parse_table(blob)
            self.assertEqual(struct.unpack_from('<H', changed, off + 174)[0], 2026)
            self.assertEqual(struct.unpack_from('<H', changed, off + 186)[0], kind)
            self.assertEqual(struct.unpack_from('<I', changed, off + 176)[0], 0x440 | flag)
            self.assertEqual(changed_catalog['players']['101']['special_type'], kind)
            self.assertEqual(changed_profile['Prf']['PrPs']['PrPl'][0]['PID'], 101)
            values.update(card_type='0 - Thường', card_year='')
            _, normal_catalog, normal_blob = editor.prepare(changed_profile, changed_catalog, changed, offsets, 101, values)
            normal, _ = editor.parse_table(normal_blob)
            self.assertEqual(struct.unpack_from('<I', normal, off + 176)[0], 0x440)
            self.assertEqual(struct.unpack_from('<H', normal, off + 174)[0], 0)
            self.assertEqual(normal_catalog['players']['101']['special_type'], 0)
        values = form(101); values.update(card_type='3 - test', card_year='1899')
        with self.assertRaises(ValueError):
            editor.prepare(profile, catalog, raw, offsets, 101, values)

    def test_card_controls_supply_year_and_restore_normal(self):
        app = editor.App()
        app.withdraw()
        try:
            app.vars['card_type'].set('3 - Special xanh')
            app.card_type_changed()
            self.assertEqual(app.vars['card_year'].get(), str(editor.datetime.date.today().year))
            self.assertEqual(str(app.card_year_field['state']), 'normal')
            app.vars['card_type'].set('0 - Thường')
            app.card_type_changed()
            self.assertEqual(app.vars['card_year'].get(), '')
            self.assertEqual(str(app.card_year_field['state']), 'disabled')
        finally:
            app.update_idletasks()
            app.destroy()

    def test_avatar_conversion_respects_size_limit(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'photo.png'
            Image.new('RGBA', (320, 200), (180, 90, 45, 255)).save(source)
            data = editor.prepare_avatar(source, 4000)
            self.assertTrue(data.startswith(b'RIFF'))
            self.assertLessEqual(len(data), 4000)
            with self.assertRaises(ValueError):
                editor.prepare_avatar(source, 1)

    def test_invalid_avatar_does_not_touch_device(self):
        app = editor.App()
        app.withdraw()
        try:
            app.profile, app.catalog, app.raw, app.offsets = fixtures()
            first = form(101); first['avatar'] = 'example.png'
            app.drafts = {101: first}
            with mock.patch.object(editor.messagebox, 'showerror') as error, mock.patch.object(editor, 'device') as device:
                app.apply()
            error.assert_called_once()
            device.assert_not_called()
        finally:
            app.update_idletasks()
            app.destroy()

    def test_nickname_and_avatar_flag(self):
        profile, catalog, raw, offsets = fixtures()
        editor.set_name(raw, offsets[101] + 80, 32, 'Old Name')
        first = form(101); first['nickname'] = 'Mendes'; first['avatar'] = 'photo.png'
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, first)
        changed, _ = editor.parse_table(blob)
        self.assertEqual(editor.read_name(changed, offsets[101] + 80, 32), 'Mendes')
        self.assertEqual(changed[offsets[101] + 176] & 0x40, 0x40)
        self.assertEqual(changed[offsets[102] + 176] & 0x40, 0)
        first['nickname'] = ''
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, first)
        self.assertEqual(editor.read_name(editor.parse_table(blob)[0], offsets[101] + 80, 32), '')

    def test_style_galleries_load_and_select(self):
        app = editor.App()
        app.withdraw()
        try:
            for kind, count, label, expected in (
                ('hair', 31, '12', '12 - Kiểu 12'),
                ('beard', 12, '0', '0 - Không râu'),
            ):
                app.show_style_gallery(kind)
                gallery = next(w for w in app.winfo_children() if isinstance(w, editor.tk.Toplevel))
                self.assertEqual(len(gallery.style_images), count)
                def descendants(widget):
                    for child in widget.winfo_children():
                        yield child
                        yield from descendants(child)
                button = next(w for w in descendants(gallery) if isinstance(w, editor.ttk.Button) and w.cget('text') == label)
                button.invoke()
                self.assertEqual(app.vars[kind].get(), expected)
        finally:
            app.update_idletasks()
            app.destroy()

    def test_beard_change_preserves_adjacent_fields(self):
        profile, catalog, raw, offsets = fixtures()
        raw[offsets[101] + 125:offsets[101] + 128] = bytes((10, 4, 2))
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, form(101))
        changed, _ = editor.parse_table(blob)
        self.assertEqual(changed[offsets[101] + 125:offsets[101] + 128], bytes((0, 4, 2)))
        invalid = form(101); invalid['beard'] = '12 - Không hợp lệ'
        with self.assertRaises(ValueError):
            editor.prepare(profile, catalog, raw, offsets, 101, invalid)

    def test_hair_color_change_preserves_style(self):
        profile, catalog, raw, offsets = fixtures()
        first = form(101)
        first['hair_color'] = '7 - Vàng rất sáng'
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, first)
        changed, _ = editor.parse_table(blob)
        self.assertEqual(struct.unpack_from('<HH', changed, offsets[101] + 118), (0, 7))
        self.assertEqual(struct.unpack_from('<H', changed, offsets[102] + 120)[0], 0)

    def test_hair_change_and_invalid_code(self):
        profile, catalog, raw, offsets = fixtures()
        first = form(101)
        first['hair'] = '12 - Kiểu 12'
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, first)
        changed, _ = editor.parse_table(blob)
        self.assertEqual(struct.unpack_from('<H', changed, offsets[101] + 118)[0], 12)
        self.assertEqual(struct.unpack_from('<H', changed, offsets[102] + 118)[0], 0)
        first['hair'] = '32 - Kiểu 32'
        with self.assertRaises(ValueError):
            editor.prepare(profile, catalog, raw, offsets, 101, first)

    def test_country_list_and_search(self):
        self.assertEqual(set(editor.COUNTRIES), set(range(215)))
        self.assertEqual(editor.COUNTRIES[137], 'Việt Nam')
        self.assertEqual(editor.COUNTRIES[170], 'Montserrat')
        app = editor.App()
        app.withdraw()
        try:
            app.show_country_picker()
            picker = next(w for w in app.winfo_children() if isinstance(w, editor.tk.Toplevel))
            search = next(w for w in picker.winfo_children() if isinstance(w, editor.ttk.Entry))
            results = next(w for w in picker.winfo_children() if isinstance(w, editor.tk.Listbox))
            search.insert(0, 'viet nam')
            self.assertEqual(results.get(0, 'end'), ('137 - Việt Nam',))
            results.selection_set(0)
            next(w for w in picker.winfo_children() if isinstance(w, editor.ttk.Button)).invoke()
            self.assertEqual(app.vars['country'].get(), '137 - Việt Nam')
        finally:
            app.update_idletasks()
            app.destroy()

    def test_form_scrolls_and_apply_button_stays_visible(self):
        app = editor.App()
        try:
            app.geometry('1000x650')
            app.update()
            self.assertLess(app.form_canvas.yview()[1], 1.0)
            app.form_canvas.yview_moveto(1.0)
            app.update()
            self.assertEqual(app.form_canvas.yview()[1], 1.0)
            self.assertTrue(app.save.winfo_viewable())
            self.assertLessEqual(app.save.winfo_rooty() + app.save.winfo_height(), app.winfo_rooty() + app.winfo_height())
        finally:
            app.update_idletasks()
            app.destroy()

    def test_face_change_is_limited_to_selected_player(self):
        profile, catalog, raw, offsets = fixtures()
        first = form(101)
        first['face'] = '9 - Mẫu 9'
        _, _, blob = editor.prepare(profile, catalog, raw, offsets, 101, first)
        changed, _ = editor.parse_table(blob)
        self.assertEqual(struct.unpack_from('<H', changed, offsets[101] + 122)[0], 9)
        self.assertEqual(struct.unpack_from('<H', changed, offsets[102] + 122)[0], 0)

    def test_face_gallery_loads_images_and_selects_code(self):
        app = editor.App()
        app.withdraw()
        try:
            app.show_face_gallery()
            gallery = next(w for w in app.winfo_children() if isinstance(w, editor.tk.Toplevel))
            self.assertEqual(len(gallery.face_images), 13)
            button = next(w for w in gallery.winfo_children() if isinstance(w, editor.ttk.Button) and w.cget('text') == 'Chọn mã 9')
            button.invoke()
            self.assertEqual(app.vars['face'].get(), '9 - Mẫu 9')
        finally:
            app.update_idletasks()
            app.destroy()

    def test_body_change_preserves_other_flags_and_unchanged_encoding(self):
        profile, catalog, raw, offsets = fixtures()
        struct.pack_into('<I', raw, offsets[101] + 176, 0x1c3)
        struct.pack_into('<I', raw, offsets[102] + 176, 0x1f3)
        first, second = form(101), form(102)
        first['body'] = '1 - Gầy'
        second['body'] = '2 - Đậm / chắc'
        _, _, blob = editor.prepare_batch(profile, catalog, raw, offsets, {101:first, 102:second})
        changed, _ = editor.parse_table(blob)
        self.assertEqual(struct.unpack_from('<I', changed, offsets[101] + 176)[0], 0x1d3)
        self.assertEqual(struct.unpack_from('<I', changed, offsets[102] + 176)[0], 0x1f3)

    def test_batch_keeps_base_rating_and_saves_both_upgrades(self):
        profile, catalog, raw, offsets = fixtures()
        first, second = form(101), form(102)
        first['current'][2] = '700'
        second['current'][3] = '800'
        changed, updated_catalog, blob = editor.prepare_batch(profile, catalog, raw, offsets, {101:first, 102:second})
        one, two = changed['Prf']['PrPs']['PrPl']
        self.assertEqual(one['PSt'][2], 700)
        self.assertEqual(two['PSt'][3], 800)
        self.assertEqual((one['IRa'], two['IRa']), (5000, 5000))
        self.assertEqual(updated_catalog['players']['101']['profile']['PSt'], [500] * 10)
        self.assertEqual(editor.parse_table(blob)[0], raw)
        self.assertEqual(profile['Prf']['PrPs']['PrPl'][0]['PSt'][2], 500)

    def test_batch_failure_does_not_mutate_inputs(self):
        profile, catalog, raw, offsets = fixtures()
        before = copy.deepcopy(profile)
        valid, invalid = form(101), form(102)
        valid['current'][0] = '900'
        invalid['current'][0] = 'invalid'
        with self.assertRaises(ValueError):
            editor.prepare_batch(profile, catalog, raw, offsets, {101:valid, 102:invalid})
        self.assertEqual(profile, before)

    def test_ui_keeps_drafts_when_switching_and_searching(self):
        profile, catalog, raw, offsets = fixtures()
        app = editor.App()
        app.withdraw()
        try:
            app.profile, app.catalog, app.raw, app.offsets = profile, catalog, raw, offsets
            app.fill_list()
            app.lst.selection_set(0); app.selected()
            app.statvars[1][2].set('700')
            app.lst.selection_clear(0, 'end'); app.lst.selection_set(1); app.selected()
            app.statvars[1][3].set('800')
            self.assertEqual(set(app.drafts), {101, 102})
            app.search.set('101'); app.update_idletasks()
            app.lst.selection_clear(0, 'end'); app.lst.selection_set(0); app.selected()
            self.assertEqual(app.statvars[1][2].get(), '700')
            self.assertEqual(app.drafts[102]['current'][3], '800')
        finally:
            app.update_idletasks()
            app.destroy()

    def test_connect_refreshes_list_after_controls_reenabled(self):
        profile, catalog, raw, offsets = fixtures()
        app = editor.App()
        app.withdraw()
        try:
            app.profile, app.catalog, app.raw, app.offsets = profile, catalog, raw, offsets
            for widget, _ in app.edit_widgets:
                widget.configure(state='disabled')
            app.done('Đã kết nối. Có 2 cầu thủ.', None)
            self.assertEqual(app.lst.size(), 2)
            self.assertEqual(app.ids, [101, 102])
        finally:
            app.update_idletasks()
            app.destroy()


if __name__ == '__main__':
    unittest.main()
