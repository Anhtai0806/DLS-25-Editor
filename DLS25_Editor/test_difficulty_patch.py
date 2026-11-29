import json
import unittest
from pathlib import Path

from difficulty_patch import patch_config


class DifficultyPatchTests(unittest.TestCase):
    def test_known_settings_and_unrelated_rules(self):
        path = Path(__file__).resolve().parents[1] / 'analysis_dls25/assets/droicer/offline26/config26.json'
        original = json.loads(path.read_bytes())
        result = json.loads(patch_config(path.read_bytes()))
        before = original['Common']['ProfileDifficulty']
        after = result['Common']['ProfileDifficulty']
        highest = max(map(max, before['LeagueRange']))
        self.assertEqual(after['LeagueRange'], [[highest, highest]] * 8)
        self.assertEqual(after['ModeAdjust'], [max(before['ModeAdjust'])] * 3)
        self.assertEqual(result['Common']['ScenarioInfo']['Procedural']['DifficultyChance'],
                         {'Easy': 0, 'Medium': 0, 'Hard': 0, 'VeryHard': 100})
        before.update(LeagueRange=after['LeagueRange'], ModeAdjust=after['ModeAdjust'])
        original['Common']['ScenarioInfo']['Procedural']['DifficultyChance'] = result['Common']['ScenarioInfo']['Procedural']['DifficultyChance']
        self.assertEqual(original, result)
        self.assertEqual(json.loads(patch_config(patch_config(path.read_bytes()))), result)


if __name__ == '__main__':
    unittest.main()
