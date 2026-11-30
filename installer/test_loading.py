import pathlib
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import editor


class LoadingTest(unittest.TestCase):
    def test_spinner_runs_and_stops_on_success_and_failure(self):
        for fail in (False, True):
            with self.subTest(fail=fail), mock.patch.object(editor.messagebox, 'showerror'):
                app = editor.App()
                release = threading.Event()
                observed = []
                def work():
                    release.wait(3)
                    if fail:
                        raise ValueError('test failure')
                    return 'Hoàn tất.'
                def check_running():
                    observed.append((app.busy, app.spinner.winfo_manager(), app.spinner_step, len(app.spinner.find_all())))
                    release.set()
                def wait_done():
                    if not app.busy:
                        app.quit()
                    else:
                        app.after(20, wait_done)
                app.run(work)
                app.after(180, check_running)
                app.after(200, wait_done)
                app.after(4000, app.quit)
                app.mainloop()
                self.assertTrue(observed[0][0])
                self.assertEqual(observed[0][1], 'pack')
                self.assertGreater(observed[0][2], 1)
                self.assertEqual(observed[0][3], 12)
                self.assertFalse(app.busy)
                self.assertEqual(app.spinner.winfo_manager(), '')
                self.assertIsNone(app.spinner_job)
                app.destroy()


if __name__ == '__main__':
    unittest.main()
