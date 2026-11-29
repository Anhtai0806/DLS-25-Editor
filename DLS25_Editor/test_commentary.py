import unittest
import zipfile
from pathlib import Path

import commentary
import editor


class CommentaryTests(unittest.TestCase):
    def test_available_names_and_alias_round_trip(self):
        apk = Path(__file__).resolve().parent / 'data' / 'installed.apk'
        with zipfile.ZipFile(apk) as archive:
            data = archive.read(commentary.LIBRARY)
        voices = commentary.voices(data)
        self.assertEqual(voices['haaland'], 17196)
        mappings = commentary.aliases(data)
        mappings[25197] = voices['haaland']
        patched = commentary.patch_library(data, mappings)
        self.assertEqual(commentary.aliases(patched), mappings)
        self.assertEqual(commentary.voices(patched), voices)
        self.assertEqual(commentary.patch_library(patched, mappings), patched)
        mappings.pop(25197)
        self.assertEqual(commentary.aliases(commentary.patch_library(patched, mappings)), mappings)
        damaged = bytearray(patched)
        damaged[0x1000] ^= 1
        with self.assertRaises(ValueError):
            commentary.aliases(damaged)

    def test_picker_filters_and_selects(self):
        app = editor.App()
        app.withdraw()
        try:
            app.commentary_voices = {'haaland': 17196, 'ndiaye': 21714}
            app.show_commentary_picker()
            window = next(w for w in app.winfo_children() if isinstance(w, editor.tk.Toplevel))
            entry = next(w for w in window.winfo_children() if isinstance(w, editor.ttk.Entry))
            choices = next(w for w in window.winfo_children() if isinstance(w, editor.tk.Listbox))
            entry.insert(0, 'haaland')
            self.assertEqual(choices.get(0, 'end'), ('haaland',))
            choices.selection_set(0)
            next(w for w in window.winfo_children() if isinstance(w, editor.ttk.Button)).invoke()
            self.assertEqual(app.vars['commentary'].get(), 'haaland')
        finally:
            app.update_idletasks()
            app.destroy()


if __name__ == '__main__':
    unittest.main()
