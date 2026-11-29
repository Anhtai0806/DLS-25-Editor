"""Raise the known offline difficulty settings without changing other rules."""
import json


def patch_config(data):
    config = json.loads(data)
    common = config['Common']
    difficulty = common['ProfileDifficulty']
    ranges = difficulty['LeagueRange']
    if len(ranges) != 8 or any(len(pair) != 2 for pair in ranges):
        raise ValueError('Cấu hình độ khó giải đấu không được hỗ trợ.')
    highest = max(value for pair in ranges for value in pair)
    difficulty['LeagueRange'] = [[highest, highest] for _ in ranges]
    adjustments = difficulty['ModeAdjust']
    if len(adjustments) != 3:
        raise ValueError('Cấu hình chế độ độ khó không được hỗ trợ.')
    difficulty['ModeAdjust'] = [max(adjustments)] * len(adjustments)
    chance = common['ScenarioInfo']['Procedural']['DifficultyChance']
    if set(chance) != {'Easy', 'Medium', 'Hard', 'VeryHard'}:
        raise ValueError('Cấu hình độ khó tình huống không được hỗ trợ.')
    chance.update(Easy=0, Medium=0, Hard=0, VeryHard=100)
    return json.dumps(config, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
