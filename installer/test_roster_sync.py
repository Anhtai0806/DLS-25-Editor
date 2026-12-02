import copy
from pathlib import Path
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'DLS25_Editor'))
import roster_sync


def profile():
    return {'Prf': {'DrT': {'Man': {'LU': list(range(1, 13)), 'Ro': [2, 3, 4, 5, 6], 'Frm': 3}},
                    'PrPs': {'PrPl': [{'PID': pid, 'PPt': [1], 'PGP': 0 if pid == 1 else 2,
                                      'En': 12345, 'PSt': [500] * 10} for pid in range(1, 13)]},
                    'DSPls': {'DSPl': [{'PID': pid, 'RPC': 7, 'Fave': True} for pid in range(1, 13)]},
                    'Cur': {'Cr': 123, 'Gm': 45}}}


class RosterSyncTest(unittest.TestCase):
    def test_benched_role_follows_replacement_and_other_data_is_preserved(self):
        state = profile()
        original = copy.deepcopy(state)
        lu = state['Prf']['DrT']['Man']['LU']
        previous = copy.deepcopy(state['Prf']['DrT']['Man'])
        lu[4], lu[11] = lu[11], lu[4]
        roster_sync.synchronize(state, previous)
        self.assertEqual(state['Prf']['DrT']['Man']['Ro'], [2, 3, 4, 12, 6])
        self.assertEqual([r['PID'] for r in state['Prf']['DSPls']['DSPl']], lu)
        self.assertTrue(all(r['Fave'] and r['RPC'] == 7 for r in state['Prf']['DSPls']['DSPl']))
        self.assertEqual(state['Prf']['PrPs'], original['Prf']['PrPs'])
        self.assertEqual(state['Prf']['Cur'], original['Prf']['Cur'])
        self.assertTrue(state[roster_sync.PENDING])
        saved = copy.deepcopy(state)
        roster_sync.synchronize(state, previous)
        self.assertEqual(state, saved)

    def test_transfer_registers_new_card_removes_old_entry_and_moves_role(self):
        state = profile()
        previous = copy.deepcopy(state['Prf']['DrT']['Man'])
        state['Prf']['DrT']['Man']['LU'][4] = 99
        cards = state['Prf']['PrPs']['PrPl']
        cards[:] = [c for c in cards if c['PID'] != 5]
        cards.append({'PID': 99, 'PPt': [1], 'PGP': 2})
        roster_sync.synchronize(state, previous)
        self.assertEqual(state['Prf']['DrT']['Man']['Ro'], [2, 3, 4, 99, 6])
        registry = {e['PID']: e for e in state['Prf']['DSPls']['DSPl']}
        self.assertNotIn(5, registry)
        self.assertEqual(registry[99], {'PID': 99, 'RPC': 0, 'Fave': False,
                                        'RPl': [{'PID': 65535}, {'PID': 65535}]})

    def test_invalid_old_role_uses_active_outfield_and_empty_role_stays_empty(self):
        state = profile()
        state['Prf']['DrT']['Man']['Ro'] = [12, 999, 65535, 4, 5]
        roster_sync.synchronize(state, copy.deepcopy(state['Prf']['DrT']['Man']))
        self.assertEqual(state['Prf']['DrT']['Man']['Ro'], [2, 2, 65535, 4, 5])

    def test_rejects_ambiguous_ownership_lineups_and_registry_before_mutating(self):
        def duplicate_lu(s): s['Prf']['DrT']['Man']['LU'][-1] = 1
        def missing_card(s): s['Prf']['PrPs']['PrPl'].pop()
        def duplicate_card(s): s['Prf']['PrPs']['PrPl'].append(copy.deepcopy(s['Prf']['PrPs']['PrPl'][0]))
        def duplicate_flag(s): s['Prf']['PrPs']['PrPl'][0]['PPt'] = [1, 1]
        def duplicate_registry(s): s['Prf']['DSPls']['DSPl'].append({'PID': 1})
        def invalid_roles(s): s['Prf']['DrT']['Man']['Ro'].pop()
        for corrupt in (duplicate_lu, missing_card, duplicate_card, duplicate_flag, duplicate_registry, invalid_roles):
            with self.subTest(corrupt=corrupt.__name__):
                state = profile()
                previous = copy.deepcopy(state['Prf']['DrT']['Man'])
                corrupt(state)
                before = copy.deepcopy(state)
                with self.assertRaises(ValueError): roster_sync.synchronize(state, previous)
                self.assertEqual(state, before)

    def test_editor_prepare_batch_synchronizes_its_copy(self):
        import editor
        original = profile()
        original['Prf']['DrT']['Man']['Ro'][0] = 12
        before = copy.deepcopy(original)
        changed, _, compressed = editor.prepare_batch(original, {'players': {}}, b'player table', {}, {})
        self.assertEqual(changed['Prf']['DrT']['Man']['Ro'][0], 2)
        self.assertEqual(len(changed['Prf']['DSPls']['DSPl']), 12)
        self.assertEqual(original, before)
        self.assertEqual(zlib.decompress(compressed), b'player table')

    def test_valid_unchanged_roster_does_not_discard_pending_game_changes(self):
        state = profile()
        original = copy.deepcopy(state)
        roster_sync.synchronize(state, copy.deepcopy(state['Prf']['DrT']['Man']))
        self.assertNotIn(roster_sync.PENDING, state)
        self.assertEqual(state, original)

    def test_role_and_formation_only_edits_also_start_handshake(self):
        for key, value in (('Ro', [3, 3, 4, 5, 6]), ('Frm', 20), ('Phi', 50), ('GKS', 1)):
            with self.subTest(key=key):
                state = profile()
                previous = copy.deepcopy(state['Prf']['DrT']['Man'])
                state['Prf']['DrT']['Man'][key] = value
                roster_sync.synchronize(state, previous)
                self.assertTrue(state[roster_sync.PENDING])
                self.assertEqual(state['Prf']['DrT']['Man'][key], value)


if __name__ == '__main__':
    unittest.main()
