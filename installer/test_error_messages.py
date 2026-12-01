import copy
import pathlib
import struct
import subprocess
import sys
from types import SimpleNamespace
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import editor


class ErrorMessagesTest(unittest.TestCase):
    def setUp(self):
        self.raw = bytearray(212)
        editor.set_name(self.raw, 12, 32, 'Test')
        editor.set_name(self.raw, 44, 48, 'Player')
        struct.pack_into('<H', self.raw, 154, 180)
        player = {'PID': 101, 'PPt': [1], 'PGP': 0, 'PSt': [500] * 10,
                  'FSt': [0] * 10, 'IRa': 5000}
        self.profile = {'Prf': {'DrT': {'Man': {'LU': [101]}}, 'PrPs': {'PrPl': [player]}}}
        self.catalog = {'rating_bias': 0, 'rating_weights': [[10000] * 10] * 2,
                        'players': {'101': {'name': 'Test Player', 'position_group': 0,
                                           'profile': copy.deepcopy(player)}}}
        self.values = dict.fromkeys(('country', 'foot', 'socks', 'body', 'face', 'hair',
                                     'hair_color', 'beard', 'position', 'card_type'), '0')
        self.values.update(first='Test', last='Player', nickname='', height='180',
                           avatar='', card_year='', base=['500'] * 10,
                           current=['500'] * 10, boost=['0'] * 10)

    def prepare(self, values):
        return editor.prepare_batch(self.profile, self.catalog, self.raw, {101: 12}, {101: values})

    def test_numeric_errors_identify_field_and_player_without_changing_sources(self):
        fields = {'country': 'Quốc gia', 'height': 'Chiều cao', 'foot': 'Chân thuận',
                  'socks': 'Kiểu tất', 'body': 'Thân hình', 'face': 'Khuôn mặt',
                  'hair': 'Kiểu tóc', 'hair_color': 'Màu tóc', 'beard': 'Kiểu râu',
                  'position': 'Vị trí', 'card_type': 'Kiểu thẻ', 'card_year': 'Năm thẻ Special'}
        before = copy.deepcopy((self.profile, self.catalog, self.raw))
        for field, label in fields.items():
            for bad in ('', 'abc', '1.5'):
                if field == 'card_year' and not bad:
                    continue  # An empty year is valid for a normal card.
                with self.subTest(field=field, bad=bad):
                    values = copy.deepcopy(self.values)
                    values[field] = bad
                    with self.assertRaises(ValueError) as raised:
                        self.prepare(values)
                    message = str(raised.exception)
                    self.assertIn(label, message)
                    self.assertIn('Test Player (ID 101)', message)
                    self.assertIn('đang để trống' if not bad else repr(bad), message)
                    self.assertNotIn('invalid literal', message)
                    self.assertEqual((self.profile, self.catalog, self.raw), before)

    def test_stats_identify_group_and_attribute(self):
        for key, label in (('base', 'Chỉ số gốc'), ('current', 'Chỉ số hiện tại'), ('boost', 'FSt')):
            with self.subTest(key=key):
                values = copy.deepcopy(self.values)
                values[key][2] = ''
                with self.assertRaisesRegex(ValueError, label + ' - Tốc độ'):
                    self.prepare(values)

    def test_valid_input_keeps_normal_card_year_optional(self):
        self.prepare(self.values)
        self.assertEqual(editor.parse_integer(' -20 ', 'FSt'), -20)
        self.assertEqual(editor.parse_integer(' 180 ', 'Chiều cao'), 180)

    def test_raw_integer_error_has_explanation_and_original_detail(self):
        try:
            int('')
        except ValueError as error:
            message = editor.error_message(error)
            self.assertIn('số nguyên', message)
            self.assertIn(str(error), message)
        self.assertEqual(editor.error_message(ValueError('Năm không hợp lệ.')), 'Năm không hợp lệ.')
        self.assertIn('RuntimeError', editor.error_message(RuntimeError()))

    def test_photo_error_preserves_diagnostics_and_never_means_path_is_free(self):
        cases = ((1, b'', b'error: device offline'),
                 (1, b'', b'run-as: package not debuggable'),
                 (127, b'run-as: exec failed for test', b''),
                 (2, b'', b''), (0, b'', b'permission denied'),
                 (1, b'run-as: permission denied', b''))
        for code, stdout, stderr in cases:
            with self.subTest(code=code, stdout=stdout, stderr=stderr):
                result = subprocess.CompletedProcess([], code, stdout, stderr)
                with mock.patch.object(editor.subprocess, 'run', return_value=result):
                    with self.assertRaises(RuntimeError) as raised:
                        editor.private_path_available('serial', 'files/101_1.webp')
                message = str(raised.exception)
                for text in ('files/101_1.webp', editor.PACKAGE, f'mã lỗi {code}', 'USB'):
                    self.assertIn(text, message)
                self.assertIn((stderr or stdout).decode() or 'không trả về thông tin lỗi', message)

    def test_command_failure_includes_status_and_both_output_streams(self):
        result = subprocess.CompletedProcess([], 2, b'extra context', b'permission denied')
        with mock.patch.object(editor.subprocess, 'run', return_value=result):
            with self.assertRaises(RuntimeError) as raised:
                editor.command(['adb', 'devices'])
        for text in ('mã lỗi 2', 'extra context', 'permission denied'):
            self.assertIn(text, str(raised.exception))

    def test_apply_shows_field_error_before_starting_phone_work(self):
        self.values['height'] = ''
        app = SimpleNamespace(drafts={101: self.values}, team_drafts={},
                              draft_team_blob=None, draft_links_blob=None,
                              profile=self.profile, catalog=self.catalog,
                              raw=self.raw, offsets={101: 12}, run=mock.Mock())
        with mock.patch.object(editor.messagebox, 'showerror') as showerror:
            editor.App.apply(app)
        message = showerror.call_args.args[1]
        self.assertIn('Chiều cao', message)
        self.assertIn('ID 101', message)
        app.run.assert_not_called()

    def test_dropdown_wheel_still_preserves_selection(self):
        app = editor.App()
        try:
            app.update()
            combos = [widget for widget, _ in app.edit_widgets if isinstance(widget, editor.ttk.Combobox)]
            self.assertTrue(combos)
            for combo in combos:
                with self.subTest(widget=str(combo)):
                    combo.configure(values=('0 - Test', '1 - Test'))
                    combo.current(0)
                    for delta in (-120, 120):
                        combo.event_generate('<MouseWheel>', delta=delta)
                        app.update()
                        self.assertEqual(combo.get(), '0 - Test')
        finally:
            app.destroy()


if __name__ == '__main__':
    unittest.main()
