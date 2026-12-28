"""Tests for tools/arenaNames/add_arena_names.py. Run from the repository root:
    python tests/arenaNamesScript_test.py
"""
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'arenaNames'))
import add_arena_names as A  # noqa: E402

NAMES = {'WreckingYard': 'Scrapyard', 'PirateCove': 'Pirate Cove', 'Named': 'Not Used', 'Empty': 'Empty One'}

# pretty printed with CRLF, as the server writes it: one new line per arena, the rest stays byte for byte
pretty = json.dumps({
    'WreckingYard': {'goals': [{'x': 1, 'name': 'not the arena'}], 'spawnLocations': []},
    'Other': {'goals': []},
    'Named': {'name': 'Admin Name', 'goals': []},
    'PirateCove': {'environment': {'theme': 'night'}, 'goals': []},
}, indent=4).replace('\n', '\r\n')
result, added = A.add_names(pretty, NAMES)
assert added == ['PirateCove', 'WreckingYard'], added
A.check(pretty, result, added, NAMES)
assert result.count('\r\n') == pretty.count('\r\n') + 2
assert '    "WreckingYard": {\r\n        "name": "Scrapyard",\r\n        "goals": [' in result
assert json.loads(result)['Named']['name'] == 'Admin Name', 'names set by an admin are kept'
assert 'Other' not in added and 'name' not in json.loads(result)['Other']
removed = [line for line in result.split('\r\n') if '"name": "Scrapyard"' not in line and '"name": "Pirate Cove"' not in line]
assert '\r\n'.join(removed) == pretty, 'nothing else changed'

# on one line, and an empty entry
compact = '{"WreckingYard":{"goals":[]},"Empty":{}}'
result, added = A.add_names(compact, NAMES)
assert result == '{"WreckingYard":{"name": "Scrapyard", "goals":[]},"Empty":{"name": "Empty One"}}', result
A.check(compact, result, added, NAMES)

# a key with an escaped quote doesn't confuse it
tricky = '{"A\\"B": {"goals": []}, "PirateCove": {"goals": []}}'
result, added = A.add_names(tricky, NAMES)
assert added == ['PirateCove'] and json.loads(result)['PirateCove']['name'] == 'Pirate Cove'

# the whole script: backup first, a second run changes nothing
folder = tempfile.mkdtemp()
try:
    path = os.path.join(folder, 'arenas.json')
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(json.dumps({'WreckingYard': {'goals': []}, 'Grid': {'goals': []}, 'Unknown': {'goals': []}}, indent=4))
    with open(path, 'rb') as f:
        original = f.read()
    assert A.main([path, '--dry-run']) == 0
    with open(path, 'rb') as f:
        assert f.read() == original, 'a dry run writes nothing'
    assert A.main([path]) == 0
    backups = [n for n in os.listdir(folder) if n.startswith('arenas.json.bak-before-names-')]
    assert len(backups) == 1, backups
    with open(os.path.join(folder, backups[0]), 'rb') as f:
        assert f.read() == original
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    assert data['WreckingYard']['name'] == 'Scrapyard' and data['Grid']['name'] == 'Concrete Grid'
    assert 'name' not in data['Unknown']
    assert A.main([path]) == 0
    assert len([n for n in os.listdir(folder) if n.startswith('arenas.json.bak')]) == 1, 'nothing to add, no new backup'
finally:
    shutil.rmtree(folder)

print('arenaNamesScript: all tests passed')
