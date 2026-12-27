"""Shrinks the .dae files that Blender exports. Plain Python, no Blender, so tests/kitSlim_test.py can run it alone."""
import re

NAMES = ("positions", "normals", "map-0")  # the arrays slim() makes shorter, a second set of texture places is left alone
PRIMITIVE = re.compile(r"<(triangles|lines|polylist|polygons|linestrips|trifans|tristrips)\b(.*?)</\1>", re.S)


def slim(file):
    """Makes an exported .dae a lot smaller: fewer digits, and every normal and place in a texture only once.
    A mesh with an edge that has no face also gets a <lines> block: its indices are remapped like those of the triangles"""
    text = file.read_text(encoding="utf-8")

    def block(found):
        part = found[0]
        remap = {}
        for name, digits, wide in (("positions", 3, 3), ("normals", 2, 3), ("map-0", 3, 2)):
            array = re.search(r'(<float_array id="[^"]*-' + name + r'-array" count=")(\d+)(">)([^<]*)(</float_array>)', part)
            if not array:
                continue
            values = array[4].split()
            seen, index = {}, []
            for i in range(0, len(values), wide):
                key = " ".join(f"{round(float(q), digits) + 0.0:.{digits}f}".rstrip("0").rstrip(".") for q in values[i:i + wide])
                index.append(seen.setdefault(key, len(seen)))
            remap[name] = index
            part = part[:array.start()] + array[1] + str(len(seen) * wide) + array[3] + " ".join(seen) + array[5] + part[array.end():]
            part = re.sub(r'(<accessor source="#[^"]*-' + name + r'-array" count=")\d+', lambda q: q[1] + str(len(seen)), part)

        def primitive(p):
            body = p[0]
            inputs = {}  # offset -> the array it points to: VERTEX to the positions, the others by the name of their source
            for q in re.finditer(r'<input semantic="(\w+)" source="#([^"]*)" offset="(\d+)"', body):
                name = "positions" if q[1] == "VERTEX" else next((n for n in NAMES if q[2].endswith("-" + n)), None)
                inputs[int(q[3])] = name
            if not inputs:
                return body
            stride = max(inputs) + 1
            tables = [remap.get(inputs.get(i)) for i in range(stride)]

            def indices(q):  # an input whose array was left alone keeps its numbers
                numbers = q[1].split()
                return "<p>" + " ".join(n if tables[i % stride] is None else str(tables[i % stride][int(n)]) for i, n in enumerate(numbers)) + "</p>"
            return re.sub(r"<p>([^<]*)</p>", indices, body)
        return PRIMITIVE.sub(primitive, part)
    file.write_text(re.sub(r"<geometry .*?</geometry>", block, text, flags=re.S), encoding="utf-8", newline="\n")
