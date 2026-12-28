"""Adds the "name" field (the name players see) to the arenas of an arenas.json, changing nothing else in it.

    python tools/arenaNames/add_arena_names.py <path to arenas.json> [--dry-run]

The names come from names.json next to this script. Each one goes in as the first line of its arena's entry, so the
rest of the file keeps its exact text. Arenas that already have a name keep it (an admin may have set it in the arena
editor), arenas that aren't in names.json are left alone. Before writing, the file is copied to
arenas.json.bak-before-names-<time>, and the result is checked: it must decode to the same data plus the new names.
"""
import json
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))


def entry_starts(text):
    """Index just after the "{" of every top-level arena entry, with its key: [(key, index)]."""
    starts = []
    depth = 0
    i = 0
    key = None
    while i < len(text):
        c = text[i]
        if c == '"':
            end = i + 1
            while text[end] != '"':
                end += 2 if text[end] == '\\' else 1
            if depth == 1:
                key = json.loads(text[i:end + 1])
            i = end + 1
            continue
        if c in '{[':
            if c == '{' and depth == 1 and key is not None:
                starts.append((key, i + 1))
                key = None
            depth += 1
        elif c in '}]':
            depth -= 1
        elif c == ',' and depth == 1:
            key = None
        i += 1
    return starts


def add_names(text, names):
    """The new text and the keys that got a name."""
    data = json.loads(text)
    newline = '\r\n' if '\r\n' in text else '\n'
    added = []
    for key, index in reversed(entry_starts(text)):
        entry = data.get(key)
        if key not in names or not isinstance(entry, dict) or isinstance(entry.get('name'), str):
            continue
        rest = text[index:]
        stripped = rest.lstrip()
        empty = stripped.startswith('}')
        if not empty and rest.startswith(('\r\n', '\n')):  # pretty printed: indent like the next line
            line = rest.lstrip('\r\n')
            indent = line[:len(line) - len(line.lstrip(' \t'))]
            insert = newline + indent + '"name": ' + json.dumps(names[key]) + ','
        else:
            insert = '"name": ' + json.dumps(names[key]) + ('' if empty else ', ')
        text = text[:index] + insert + text[index:]
        added.append(key)
    return text, sorted(added)


def check(before, after, added, names):
    old, new = json.loads(before), json.loads(after)
    for key in added:
        assert new[key].pop('name') == names[key], key
    assert old == new, 'something else changed'


def main(argv):
    args = [a for a in argv if not a.startswith('--')]
    if len(args) != 1:
        print(__doc__)
        return 2
    path = args[0]
    with open(os.path.join(HERE, 'names.json'), encoding='utf-8') as f:
        names = json.load(f)
    with open(path, 'rb') as f:
        raw = f.read()
    text = raw.decode('utf-8-sig')
    bom = raw.startswith(b'\xef\xbb\xbf')
    result, added = add_names(text, names)
    check(text, result, added, names)
    skipped = sorted(k for k in json.loads(text) if k not in added)
    print('Adds a name to %d arenas: %s' % (len(added), ', '.join('%s = %s' % (k, names[k]) for k in added) or '-'))
    if skipped:
        print('Left alone (already named or not in names.json): ' + ', '.join(skipped))
    if '--dry-run' in argv or not added:
        return 0
    backup = path + '.bak-before-names-' + time.strftime('%Y%m%d-%H%M%S')
    shutil.copy2(path, backup)
    print('Backup: ' + backup)
    with open(path, 'wb') as f:
        f.write((b'\xef\xbb\xbf' if bom else b'') + result.encode('utf-8'))
    print('Wrote ' + path)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
