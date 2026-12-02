"""Keep owned cards, lineup registration and on-pitch roles consistent."""


PENDING = 'editor_roster_sync25'


def synchronize(profile, previous_manager):
    """Finalize a prepared profile against the manager snapshot before its edits."""
    data = profile['Prf']
    manager = data['DrT']['Man']
    lineup = manager['LU']
    if (not isinstance(lineup, list) or len(lineup) > 64
            or any(type(pid) is not int or not 0 <= pid < 65535 for pid in lineup)
            or len(set(lineup)) != len(lineup)):
        raise ValueError('Đội hình có ID không hợp lệ, trùng cầu thủ hoặc vượt 64 người.')
    owned = {}
    for card in data['PrPs']['PrPl']:
        pools = card.get('PPt', [])
        if not isinstance(pools, list):
            raise ValueError('Trạng thái thẻ cầu thủ không hợp lệ.')
        if 1 not in pools:
            continue
        pid = card['PID']
        if type(pid) is not int or not 0 <= pid < 65535 or pools.count(1) != 1 or pid in owned:
            raise ValueError('Thẻ sở hữu bị trùng cầu thủ hoặc trùng cờ sở hữu.')
        owned[pid] = card
    if set(lineup) != set(owned):
        raise ValueError('Đội hình và thẻ cầu thủ sở hữu không khớp; chưa ghi thay đổi.')

    starters = lineup[:11]
    fallback = next((pid for pid in starters if owned[pid].get('PGP') != 0),
                    starters[0] if starters else 65535)
    replacements = {pid: starters[i] for i, pid in enumerate(previous_manager['LU'][:11])
                    if i < len(starters)}
    roles = manager.get('Ro')
    updated_roles = []
    if roles is not None:
        if not isinstance(roles, list) or len(roles) != 5 or any(type(pid) is not int for pid in roles):
            raise ValueError('Danh sách vai trò phải có đúng 5 ID cầu thủ.')
        for pid in roles:
            # A role cannot remain on a player moved to the bench or transferred out.
            updated_roles.append(pid if pid in starters or pid == 65535
                                 else replacements.get(pid, fallback))

    registry = data.get('DSPls', {}).get('DSPl', [])
    entries = {}
    for entry in registry:
        pid = entry['PID']
        if pid in entries:
            raise ValueError('Danh sách đăng ký có cầu thủ bị trùng.')
        entries[pid] = entry
    updated_registry = [entries.get(pid, {'PID': pid, 'RPC': 0, 'Fave': False,
                                         'RPl': [{'PID': 65535}, {'PID': 65535}]})
                        for pid in lineup]
    changed = (any(manager.get(key) != previous_manager.get(key) for key in ('LU', 'Frm', 'Phi', 'GKS'))
               or updated_roles != previous_manager.get('Ro', []))
    if roles is not None:
        manager['Ro'] = updated_roles
    data.setdefault('DSPls', {})['DSPl'] = updated_registry
    if changed:
        profile[PENDING] = True
