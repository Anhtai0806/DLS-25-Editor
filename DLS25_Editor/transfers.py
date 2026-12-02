"""Prepare direct transfers without touching the phone or spending currency."""
import copy
import struct
import zlib

import roster_sync
import team_data

MY_TEAM = -1
ROLE_BITS = (2, 16, 32, 4, 8)


def club_ids(team_catalog, teams_blob):
    raw=zlib.decompress(teams_blob)
    kinds={struct.unpack_from('<I',raw,12+456*i)[0]:struct.unpack_from('<I',raw,16+456*i)[0]
           for i in range(struct.unpack_from('<I',raw,8)[0])}
    known=set(team_catalog.get('club_ids',[]))
    national=set(team_catalog.get('national_ids',[]))
    club_kinds={kinds[tid] for tid in known if tid in kinds}
    national_kinds={kinds[tid] for tid in national if tid in kinds}
    # Unnamed teams can share a known league; ambiguous/special groups stay untouched.
    certain=club_kinds-national_kinds-set(range(9,14))-{17,0xffffffff}
    return (known | {tid for tid,kind in kinds.items() if kind in certain})-national


def squad_capacity(profile, config):
    try:
        level = profile['Prf']['Sta']['Fac'][2]
        capacity = config['Common']['Stadium']['AccomodationBoosts']['MaxSquadSize'][level]
    except (KeyError, IndexError, TypeError):
        raise ValueError('Không đọc được sức chứa đội của bạn. Hãy kết nối lại.') from None
    if type(level) is not int or level < 0 or type(capacity) is not int or not 16 <= capacity <= 64:
        raise ValueError('Sức chứa đội không hợp lệ.')
    return capacity


def replacement(players, outgoing, group, selected=None):
    candidates = [p for p in players[11:] if p['pid'] != outgoing and p['flags'] == 0
                  and (group(p['pid']) == 0) == (group(outgoing) == 0)]
    if selected is not None:
        candidates = [p for p in candidates if p['pid'] == selected]
    else:
        candidates.sort(key=lambda p: group(p['pid']) != group(outgoing))
    if not candidates:
        raise ValueError('Đội nguồn không còn dự bị phù hợp để thay người đá chính. Chọn người khác hoặc bổ sung cầu thủ trước.')
    return candidates[0]


def validate(profile, catalog, teams_blob, links_blob, capacity, affected):
    lineup=profile['Prf']['DrT']['Man']['LU']
    cards={c['PID']:c for c in profile['Prf']['PrPs']['PrPl'] if 1 in c.get('PPt',[])}
    if not 16 <= len(lineup) <= capacity or not lineup or cards[lineup[0]]['PGP']!=0:
        raise ValueError('Đội của tôi phải đủ 16 người, không vượt sức chứa và có thủ môn đá chính. Kiểm tra cả các nháp sửa vị trí.')
    tables=team_data.read_tables(teams_blob,links_blob)
    for tid in affected:
        rows=tables[tid]['players']
        keepers=[row for row in rows[:11] if row['slot']==0]
        if len(rows)<11 or len(keepers)!=1 or catalog['players'][str(keepers[0]['pid'])]['position_group']!=0:
            raise ValueError(f'CLB {tid} thiếu đội hình hoặc thủ môn hợp lệ. Kiểm tra các nháp sửa vị trí trước khi áp dụng.')


def move(profile, catalog, teams_blob, links_blob, team_catalog, capacity, *,
         pid, source, destination, source_replacement=None, target_starter=None):
    if type(pid) is not int or str(pid) not in catalog['players']:
        raise ValueError('Cầu thủ không tồn tại trong danh mục.')
    tables = team_data.read_tables(teams_blob, links_blob)
    clubs = club_ids(team_catalog,teams_blob)
    if destination not in clubs | {MY_TEAM} or destination != MY_TEAM and destination not in tables:
        raise ValueError('Hãy chọn một CLB có dữ liệu hoặc Đội của tôi làm đích.')
    if source == destination or source is not None and source not in clubs | {MY_TEAM}:
        raise ValueError('Đội nguồn và đội đích phải khác nhau và là đội được hỗ trợ.')
    owned = profile['Prf']['DrT']['Man']['LU']
    if (pid in owned) != (source == MY_TEAM):
        raise ValueError('Trạng thái sở hữu đã thay đổi. Cầu thủ sở hữu phải chuyển từ Đội của tôi.')
    if source not in (None, MY_TEAM) and (source not in tables or pid not in [p['pid'] for p in tables[source]['players']]):
        raise ValueError('Cầu thủ không còn trong CLB nguồn.')
    if destination != MY_TEAM and any(p['pid'] == pid for p in tables[destination]['players']) and source != MY_TEAM:
        raise ValueError('Cầu thủ đã có trong CLB đích.')
    result, cat = copy.deepcopy(profile), copy.deepcopy(catalog)
    data, item = result['Prf'], cat['players'][str(pid)]
    manager = data['DrT']['Man']
    previous_manager = copy.deepcopy(manager)
    cards = data['PrPs']['PrPl']
    def group(player_id):
        card = next((c for c in cards if c['PID'] == player_id and 1 in c.get('PPt', [])), None)
        return card['PGP'] if card else cat['players'][str(player_id)]['position_group']
    raw_teams, raw_links = bytearray(zlib.decompress(teams_blob)), bytearray(zlib.decompress(links_blob))
    offsets = {struct.unpack_from('<I', raw_teams, 12 + 456*i)[0]: i for i in range(len(tables))}
    changed = set()

    def update_roles(tid, outgoing, incoming, flags):
        rows = tables[tid]['players']
        off = 12 + 456 * offsets[tid]
        for j, bit in enumerate(ROLE_BITS):
            role = struct.unpack_from('<I', raw_teams, off + 324 + j*4)[0]
            if role == outgoing or flags & bit:
                struct.pack_into('<I', raw_teams, off + 324 + j*4, incoming)
                for row in rows:
                    row['flags'] &= ~bit
                    if row['pid'] == incoming:
                        row['flags'] |= bit

    def remove_native(tid, selected=None):
        rows = tables[tid]['players']
        index = next(i for i, row in enumerate(rows) if row['pid'] == pid)
        outgoing = rows[index]
        if len(rows) <= 11:
            raise ValueError(f'CLB {tid} cần giữ ít nhất 11 cầu thủ.')
        if index < 11:
            promoted = replacement(rows, pid, group, selected)
            rows.remove(promoted)
            rows[index] = dict(promoted, slot=outgoing['slot'], flags=outgoing['flags'])
            successor = promoted['pid']
        else:
            rows.pop(index)
            successor = next((r['pid'] for r in rows[:11] if group(r['pid']) == group(pid)), rows[1]['pid'])
        update_roles(tid, pid, successor, outgoing['flags'] & ~1)
        changed.add(tid)

    if source == MY_TEAM:
        lineup = manager['LU']
        if len(lineup) <= 16:
            raise ValueError('Đội của tôi phải giữ ít nhất 16 cầu thủ.')
        if group(pid) == 0 and sum(group(p) == 0 for p in lineup) <= 1:
            raise ValueError('Không thể chuyển thủ môn cuối cùng ra khỏi đội.')
        index = lineup.index(pid)
        if index < 11:
            rows = [{'pid': p, 'flags': int(i < 11)} for i, p in enumerate(lineup)]
            promoted = replacement(rows, pid, group, source_replacement)['pid']
            j = lineup.index(promoted)
            lineup[index], lineup[j] = lineup[j], lineup[index]
        lineup.remove(pid)
        for card in cards:
            if card['PID'] == pid:
                card['PPt'] = [pool for pool in card.get('PPt', []) if pool != 1]
        cards[:] = [card for card in cards if card.get('PPt')]

    # Native registrations remember the former club while the owned-player filter hides its card.
    for tid in sorted(clubs & set(tables)):
        if tid != destination and any(row['pid'] == pid for row in tables[tid]['players']):
            if destination == MY_TEAM:
                rows = tables[tid]['players']
                if pid in [row['pid'] for row in rows[:11]]:
                    replacement(rows, pid, group)
            else:
                remove_native(tid, source_replacement if tid == source else None)

    if destination == MY_TEAM:
        if type(capacity) is not int or not 16 <= capacity <= 64 or len(manager['LU']) >= capacity:
            raise ValueError('Đội của tôi đã đầy theo sức chứa hiện tại.')
        if not item.get('available') or item.get('hidden') or item.get('retired'):
            raise ValueError('Cầu thủ này chưa được bản game hỗ trợ nhận vào đội.')
        existing = [c for c in cards if c['PID'] == pid]
        for pool in (0, 4):
            if sum(pool in c.get('PPt', []) for c in existing) > 1:
                raise ValueError('Có nhiều thẻ thị trường/mua lại trùng nhau; chưa thể chuyển an toàn.')
        card = copy.deepcopy(next((c for pool in (0, 4) for c in existing if pool in c.get('PPt', [])), item['profile']))
        for entry in existing:
            entry['PPt'] = [pool for pool in entry.get('PPt', []) if pool not in (0, 4)]
        cards[:] = [entry for entry in cards if entry.get('PPt')]
        shirts = {c.get('ShN') for c in cards if 1 in c.get('PPt', [])}
        card.update(PPt=[1], Sig=True, En=37500, ShN=next(n for n in range(1, 100) if n not in shirts))
        cards.append(card)
        lineup = manager['LU']
        lineup.append(pid)
        if target_starter is not None:
            if target_starter not in lineup[:11] or (group(target_starter) == 0) != (group(pid) == 0):
                raise ValueError('Vị trí đá chính không phù hợp; thủ môn phải thay thủ môn.')
            index = lineup.index(target_starter)
            lineup[index], lineup[-1] = lineup[-1], lineup[index]
        elif len(lineup) > 19:
            lineup[18], lineup[-1] = lineup[-1], lineup[18]
    else:
        rows = tables[destination]['players']
        if any(row['pid'] == pid for row in rows):
            if target_starter is not None:
                raise ValueError('Cầu thủ trở về CLB gốc sẽ giữ vị trí hiện có. Có thể đổi đội hình sau khi chuyển.')
        else:
            if len(rows) >= 64:
                raise ValueError('CLB đích đã đủ 64 cầu thủ.')
            shirts = {row['shirt'] for row in rows}
            incoming = {'pid': pid, 'shirt': next(n for n in range(1, 100) if n not in shirts),
                        'slot': item['position'], 'flags': 0}
            if not 0 <= incoming['slot'] <= 24:
                raise ValueError('Vị trí cầu thủ chưa được hỗ trợ.')
            if target_starter is not None:
                if target_starter not in [row['pid'] for row in rows[:11]] or (group(target_starter) == 0) != (group(pid) == 0):
                    raise ValueError('Vị trí đá chính không phù hợp; thủ môn phải thay thủ môn.')
                index = next(i for i, row in enumerate(rows) if row['pid'] == target_starter)
                displaced = rows[index]
                incoming.update(slot=displaced['slot'], flags=displaced['flags'])
                rows[index] = incoming
                rows.append(dict(displaced, flags=0))
                update_roles(destination, target_starter, pid, displaced['flags'] & ~1)
            else:
                rows.append(incoming)
            changed.add(destination)

    if destination != MY_TEAM:
        item['native_teams'] = [tid for tid in item.get('native_teams', []) if tid not in clubs]
        item['native_teams'].insert(0, destination)
    for section, field in (('TrMP', 'TrMPI'), ('PrEM', 'ScPl'), ('RcPls', 'RcPl')):
        if field in data.get(section, {}):
            data[section][field] = [offer for offer in data[section][field] if offer['PID'] != pid]
    if not data.get('PrEM', {}).get('ScPl') and 'PrEM' in data:
        data['PrEM']['SRT'] = 0
    if source == MY_TEAM or destination == MY_TEAM:
        result.pop('matchday_pending_signing', None)
        result.pop('matchday_repair_pending', None)
    roster_sync.synchronize(result, previous_manager)
    for tid in changed:
        rows = tables[tid]['players']
        off = 12 + 520 * offsets[tid]
        struct.pack_into('<I', raw_links, off + 4, len(rows))
        raw_links[off + 8:off + 520] = bytes(512)
        for i, row in enumerate(rows):
            struct.pack_into('<BBHI', raw_links, off + 8 + 8*i, row['shirt'], row['slot'], row['flags'], row['pid'])
    new_teams, new_links = zlib.compress(raw_teams, 9), zlib.compress(raw_links, 9)
    validate(result,cat,new_teams,new_links,capacity,changed)
    return result, cat, new_teams, new_links, sorted(changed)
