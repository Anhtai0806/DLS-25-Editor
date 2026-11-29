import struct
import unittest
import zlib

import team_data


class TeamDataTests(unittest.TestCase):
    def test_patterns_exclude_missing_ambiguous_and_repeated_slots(self):
        def team(code,slots):return {'formation':code,'players':[{'slot':s} for s in slots]}
        teams={1:team(3,range(11)),2:team(20,range(10)),3:team(4,[0]*11),
               4:team(7,range(11)),5:team(7,range(1,12)),6:team(99,range(11))}
        self.assertEqual(team_data.formation_patterns(teams),{3:tuple(range(11))})

    def test_all_formation_names_cover_the_game_picker(self):
        self.assertEqual(len(team_data.FORMATION_NAMES),28)
        self.assertEqual(len(set(team_data.FORMATION_NAMES)),28)
        for code,name in enumerate(team_data.FORMATION_NAMES):
            self.assertEqual(team_data.formation_name(code),name)
            self.assertEqual(sum(map(int,name.split('-'))),10)
        self.assertEqual(team_data.formation_name(3),'4-2-3-1')
        self.assertEqual(team_data.formation_name(20),'3-5-2')
        self.assertEqual(team_data.formation_name(27),'4-5-1')
        self.assertIn('không được hỗ trợ',team_data.formation_name(99))

    def tables(self):
        teams = bytearray(struct.pack('<III', 134300, 4, 1) + bytes(456))
        links = bytearray(struct.pack('<III', 134300, 2, 1) + bytes(520))
        struct.pack_into('<I', teams, 12, 42)
        teams[27] = 3
        struct.pack_into('<II', links, 12, 42, 1)
        struct.pack_into('<BBHI', links, 20, 7, 16, 33, 17588)
        return teams, links

    def test_reads_records(self):
        teams, links = self.tables()
        result = team_data.read_tables(zlib.compress(teams), zlib.compress(links))
        self.assertEqual(result[42]['formation'], 3)
        self.assertEqual(result[42]['players'], [{'pid': 17588, 'shirt': 7, 'slot': 16, 'flags': 33}])

    def test_rejects_mismatched_team_and_invalid_count(self):
        teams, links = self.tables()
        struct.pack_into('<I', links, 12, 43)
        with self.assertRaises(ValueError):
            team_data.read_tables(zlib.compress(teams), zlib.compress(links))

    def test_swap_starter_and_reserve_and_preserve_other_records(self):
        teams, links = self.tables()
        struct.pack_into('<II', links, 12, 42, 12)
        for i in range(12):
            struct.pack_into('<BBHI', links, 20 + 8 * i, i + 1, 0 if i in (0, 11) else i, int(i < 11), 100 + i)
        result = team_data.swap_lineup(zlib.compress(teams), zlib.compress(links), 42, 100, 111)
        decoded = team_data.read_tables(zlib.compress(teams), result)[42]['players']
        self.assertEqual((decoded[0]['pid'], decoded[0]['flags']), (111, 1))
        self.assertEqual((decoded[11]['pid'], decoded[11]['flags']), (100, 0))
        self.assertEqual(zlib.decompress(result)[28:108], bytes(links[28:108]))
        with self.assertRaises(ValueError):
            team_data.swap_lineup(zlib.compress(teams), zlib.compress(links), 42, 100, 101)
        struct.pack_into('<H', links, 22, 3)
        with self.assertRaises(ValueError):
            team_data.swap_lineup(zlib.compress(teams), zlib.compress(links), 42, 100, 111)
        struct.pack_into('<II', links, 12, 42, 65)
        with self.assertRaises(ValueError):
            team_data.read_tables(zlib.compress(teams), zlib.compress(links))

    def test_change_formation_preserves_players_and_flags(self):
        teams = bytearray(struct.pack('<III', 134300, 4, 2) + bytes(2 * 456))
        links = bytearray(struct.pack('<III', 134300, 2, 2) + bytes(2 * 520))
        for i, (tid, formation) in enumerate(((42, 20), (43, 3))):
            struct.pack_into('<I', teams, 12 + 456 * i, tid)
            teams[12 + 456 * i + 15] = formation
            struct.pack_into('<II', links, 12 + 520 * i, tid, 11)
            for j in range(11):
                struct.pack_into('<BBHI', links, 20 + 520 * i + 8 * j, j + 1, j + (10 if i == 0 else 0), 1, 1000 + 20 * i + j)
        new_teams, new_links = team_data.change_formation(zlib.compress(teams), zlib.compress(links), 42, 3)
        decoded = team_data.read_tables(new_teams, new_links)
        self.assertEqual(decoded[42]['formation'], 3)
        self.assertEqual([p['slot'] for p in decoded[42]['players']], list(range(11)))
        self.assertEqual([p['pid'] for p in decoded[42]['players']], list(range(1000, 1011)))
        self.assertEqual(zlib.decompress(new_links)[532:], bytes(links[532:]))
        with self.assertRaises(ValueError):
            team_data.change_formation(zlib.compress(teams), zlib.compress(links), 42, 9)


if __name__ == '__main__':
    unittest.main()
