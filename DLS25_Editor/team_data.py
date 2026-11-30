"""Read DLS25 team tables and make validated lineup changes."""
import struct
import zlib

# Native formation-name order in libDLS25.so (.rodata 0xbb6920),
# checked against all eight groups in the game's formation picker.
FORMATION_NAMES = (
    '4-4-2', '4-1-2-1-2', '4-3-1-2', '4-2-3-1', '4-1-4-1', '4-4-1-1',
    '4-3-3', '4-1-2-3', '5-3-2', '5-2-1-2', '3-4-3', '3-2-3-2',
    '5-4-1', '5-2-3', '4-1-3-2', '4-2-2-2', '4-3-2-1', '4-2-1-3',
    '5-2-2-1', '5-1-2-1-1', '3-5-2', '3-1-4-2', '3-5-1-1', '3-4-1-2',
    '3-4-2-1', '3-1-2-1-3', '3-3-1-3', '4-5-1',
)

# Native lineup slots, viewed from our goal (bottom) towards the opponent.
SLOT_POSITIONS = {
    0: (.5, .91), 1: (.12, .74), 2: (.88, .74),
    3: (.34, .78), 4: (.5, .78), 5: (.66, .78),
    6: (.1, .62), 7: (.9, .62), 8: (.5, .63),
    9: (.35, .63), 10: (.65, .63), 11: (.5, .49),
    12: (.34, .49), 13: (.66, .49), 14: (.35, .34), 15: (.65, .34),
    16: (.88, .46), 17: (.12, .46), 18: (.5, .34),
    19: (.5, .12), 20: (.12, .22), 21: (.88, .22),
    22: (.5, .25), 23: (.34, .12), 24: (.66, .12),
}


def formation_name(code):
    return FORMATION_NAMES[code] if 0 <= code < len(FORMATION_NAMES) else f'Mã {code} (không được hỗ trợ)'


def lineup_positions(team):
    players=team['players'][:11]
    if not 0 <= team['formation'] < len(FORMATION_NAMES) or len(players)!=11 or any(p['slot'] not in SLOT_POSITIONS for p in players):
        return {p['pid']:SLOT_POSITIONS[p['slot']] for p in players if p['slot'] in SLOT_POSITIONS}
    rows=[1,*map(int,FORMATION_NAMES[team['formation']].split('-'))]
    ordered=sorted(players,key=lambda p:-(.1 if p['slot']==19 else SLOT_POSITIONS[p['slot']][1]))
    result={};cursor=0
    for row,count in enumerate(rows):
        line=sorted(ordered[cursor:cursor+count],key=lambda p:SLOT_POSITIONS[p['slot']][0])
        for i,player in enumerate(line):
            result[player['pid']]=(.5 if count==1 else .12+.76*i/(count-1),.9-.8*row/(len(rows)-1))
        cursor+=count
    return result


def formation_patterns(teams):
    patterns = {}
    for team in teams.values():
        if len(team['players']) >= 11:
            patterns.setdefault(team['formation'], set()).add(tuple(p['slot'] for p in team['players'][:11]))
    return {code: next(iter(slots)) for code, slots in patterns.items()
            if 0 <= code < len(FORMATION_NAMES) and len(slots) == 1 and len(set(next(iter(slots)))) == 11}


def read_tables(teams_blob, links_blob):
    teams, links = zlib.decompress(teams_blob), zlib.decompress(links_blob)
    if len(teams) < 12 or len(links) < 12:
        raise ValueError('Dữ liệu đội bóng bị thiếu.')
    version, kind, count = struct.unpack_from('<III', teams)
    if (version, kind) != (134300, 4) or len(teams) != 12 + count * 456:
        raise ValueError('Định dạng teams.dat không được hỗ trợ.')
    if struct.unpack_from('<III', links) != (version, 2, count) or len(links) != 12 + count * 520:
        raise ValueError('Định dạng teamplayerlinks.dat không được hỗ trợ.')
    result = {}
    for i in range(count):
        team_offset, link_offset = 12 + i * 456, 12 + i * 520
        tid = struct.unpack_from('<I', teams, team_offset)[0]
        link_id, size = struct.unpack_from('<II', links, link_offset)
        if tid != link_id or tid in result or size > 64:
            raise ValueError('Dữ liệu liên kết đội không hợp lệ.')
        players = []
        for j in range(size):
            shirt, slot, flags, pid = struct.unpack_from('<BBHI', links, link_offset + 8 + j * 8)
            players.append({'pid': pid, 'shirt': shirt, 'slot': slot, 'flags': flags})
        if len({p['pid'] for p in players}) != len(players):
            raise ValueError('ID cầu thủ bị trùng trong đội.')
        result[tid] = {'formation': teams[team_offset + 15], 'players': players}
    return result


def swap_lineup(teams_blob, links_blob, tid, first_pid, second_pid):
    teams = read_tables(teams_blob, links_blob)
    if tid not in teams or first_pid == second_pid:
        raise ValueError('Đội hoặc cầu thủ đã chọn không hợp lệ.')
    players = teams[tid]['players']
    indices = {entry['pid']: i for i, entry in enumerate(players)}
    if first_pid not in indices or second_pid not in indices:
        raise ValueError('Cầu thủ không còn trong đội.')
    i, j = indices[first_pid], indices[second_pid]
    if (i < 11) == (j < 11):
        raise ValueError('Hãy chọn một cầu thủ đá chính và một cầu thủ dự bị.')
    a, b = players[i], players[j]
    if a['flags'] != int(i < 11) or b['flags'] != int(j < 11):
        raise ValueError('Cầu thủ có vai trò đặc biệt; chưa thể đổi an toàn.')
    raw = bytearray(zlib.decompress(links_blob))
    count = struct.unpack_from('<I', raw, 8)[0]
    for index in range(count):
        off = 12 + index * 520
        if struct.unpack_from('<I', raw, off)[0] == tid:
            left, right = off + 8 + i * 8, off + 8 + j * 8
            first, second = bytearray(raw[left:left + 8]), bytearray(raw[right:right + 8])
            struct.pack_into('<H', first, 2, int(j < 11))
            struct.pack_into('<H', second, 2, int(i < 11))
            first[1], second[1] = b['slot'], a['slot']
            raw[left:left + 8], raw[right:right + 8] = second, first
            return zlib.compress(raw, 9)
    raise ValueError('Không tìm thấy đội trong dữ liệu.')


def change_formation(teams_blob, links_blob, tid, formation):
    teams = read_tables(teams_blob, links_blob)
    if tid not in teams or type(formation) is not int or not 0 <= formation <= 27:
        raise ValueError('Đội hoặc sơ đồ chưa được hỗ trợ.')
    patterns = formation_patterns(teams)
    if formation not in patterns or len(teams[tid]['players']) < 11:
        raise ValueError('Không xác định được mẫu vị trí sơ đồ duy nhất.')
    slots = patterns[formation]
    if len(set(slots)) != 11:
        raise ValueError('Mẫu vị trí sơ đồ không hợp lệ.')
    raw_teams = bytearray(zlib.decompress(teams_blob))
    raw_links = bytearray(zlib.decompress(links_blob))
    for index in range(struct.unpack_from('<I', raw_teams, 8)[0]):
        team_offset, link_offset = 12 + 456 * index, 12 + 520 * index
        if struct.unpack_from('<I', raw_teams, team_offset)[0] == tid:
            raw_teams[team_offset + 15] = formation
            for i, slot in enumerate(slots):
                raw_links[link_offset + 9 + 8 * i] = slot
            return zlib.compress(raw_teams, 9), zlib.compress(raw_links, 9)
    raise ValueError('Không tìm thấy đội trong dữ liệu.')
