"""Reads BeamNG jbeam and .pc files and resolves which parts a config really spawns with."""
import json
import re
from pathlib import Path

TOKEN = re.compile(r'''
    (?P<skip>[\s,]+|//[^\n]*|/\*.*?\*/)
  | (?P<string>"(?:[^"\\]|\\.)*")
  | (?P<punct>[{}\[\]:])
  | (?P<word>[^\s,{}\[\]:"/]+)
''', re.X | re.S)


def parse(text):
    """Parses jbeam: JSON with comments, and with commas optional."""
    tokens, pos = [], 0
    while pos < len(text):
        match = TOKEN.match(text, pos)
        if not match:
            raise ValueError(f"unexpected {text[pos:pos + 20]!r} at line {text.count(chr(10), 0, pos) + 1}")
        if match.lastgroup != "skip":
            tokens.append((match.lastgroup, match.group()))
        pos = match.end()
    index = 0

    def value():
        nonlocal index
        kind, token = tokens[index]
        index += 1
        if kind == "string":
            return json.loads(token, strict=False)
        if token == "{":
            result = {}
            while tokens[index][1] != "}":
                key = value()
                if tokens[index][1] != ":":
                    raise ValueError(f"expected ':' after {key!r}")
                index += 1
                result[key] = value()
            index += 1
            return result
        if token == "[":
            result = []
            while tokens[index][1] != "]":
                result.append(value())
            index += 1
            return result
        if token in ("true", "false"):
            return token == "true"
        if token == "null":
            return None
        try:
            return float(token)
        except ValueError:
            raise ValueError(f"unexpected token {token!r}") from None

    try:
        result = value()
    except IndexError:
        raise ValueError("file ends too early") from None
    if index != len(tokens):
        raise ValueError(f"extra content after the end: {tokens[index][1]!r}")
    return result


PART_START = re.compile(r'"([^"\n]+)"\s*:[\s,]*\{')


class Parts:
    """The parts in the given folders by name, parsed when asked for. A later folder wins, like a mod over the game."""

    def __init__(self, folders, base=None):
        """base: Parts of folders that come before these, so shared folders are only read once."""
        self.files = {name: list(paths) for name, paths in base.files.items()} if base else {}  # part name -> files, the last one wins
        self.parsed = base.parsed if base else {}
        for folder in folders:
            for path in sorted(Path(folder).rglob("*.jbeam")):
                names = PART_START.findall(path.read_text(encoding="utf-8-sig", errors="replace"))
                for name in dict.fromkeys(names):  # once per file, sections like "information" match too
                    self.files.setdefault(name, []).append(path)

    def get(self, name):
        for path in reversed(self.files.get(name, [])):
            if path not in self.parsed:
                try:
                    self.parsed[path] = parse(path.read_text(encoding="utf-8-sig", errors="replace"))
                except ValueError as error:
                    raise ValueError(f"{path}: {error}") from None
            if name in self.parsed[path]:
                return self.parsed[path][name]
        return None


def slots(part):
    """(name, allowed types, default part) of every slot in a part, for both slot formats."""
    rows = part.get("slots2")
    if rows:
        header = ["name"] + rows[0][1:]  # some files call the first column "type"
        for row in rows[1:]:
            if isinstance(row, list):
                entry = dict(zip(header, row))
                yield entry["name"], entry["allowTypes"], entry.get("default", "")
        return
    for row in part.get("slots", [])[1:]:
        if isinstance(row, list):
            yield row[0], [row[0]], row[1]


def slot_types(part):
    kind = part.get("slotType", [])
    return kind if isinstance(kind, list) else [kind]


def resolve(config, parts):
    """Walks the part tree like the game. Returns (parts in load order, problems, slots the car doesn't have)."""
    chosen = config["parts"]
    used, problems, seen = [], [], set()

    def visit(name):
        used.append(name)
        for slot, allowed, default in slots(parts.get(name)):
            seen.add(slot)
            pick = chosen.get(slot, default)
            if not pick:
                continue
            part = parts.get(pick)
            if part is None:
                problems.append(f"{slot}: part {pick} does not exist")
            elif not set(slot_types(part)) & set(allowed):
                problems.append(f"{slot}: part {pick} does not fit (it is for {slot_types(part)})")
            else:
                visit(pick)

    visit(config["mainPartName"])
    unused = [slot for slot, pick in chosen.items() if pick and slot not in seen]
    return used, problems, unused
