"""
SuperTux's Lisp-style data format (.stl levels, .strf tile sets, .sprite files).

Reading:   parse(text) -> nested lists of strings, e.g.
           (tilemap (solid #t) (width 3))  ->  ["tilemap", ["solid", "#t"], ["width", "3"]]
           get / value / children look things up inside a parsed node.
Writing:   node(...) and prop(...) build the same nested lists from Python
           values; write(node) turns them back into indented text.
"""
import re

_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|;[^\n]*|\(|\)|[^\s()";]+')


# ── Reading ──────────────────────────────────────────────────────────────────
def parse(text):
    """Parse S-expression text into nested lists of string tokens."""
    stack = [[]]
    for tok in _TOKEN.findall(text):
        if tok.startswith(";"):                    # comment
            continue
        if tok == "(":
            stack.append([])
        elif tok == ")":
            if len(stack) == 1:
                raise ValueError("unbalanced parentheses")
            done = stack.pop()
            stack[-1].append(done)
        else:
            stack[-1].append(tok)
    if len(stack) != 1:
        raise ValueError("unbalanced parentheses")
    return stack[0][0] if stack[0] else []


def parse_file(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        return parse(f.read())


def children(node, key=None):
    """Child nodes (lists), optionally only those whose head is `key`."""
    return [c for c in node[1:] if isinstance(c, list) and c and (key is None or c[0] == key)]


def get(node, key, default=None):
    """First child node whose head is `key`: get(obj, "x") -> ["x", "64"]."""
    for c in children(node, key):
        return c
    return default


def value(node, key, default=None, cast=str):
    """The single value of a child: value(obj, "x", 0, int) -> 64."""
    c = get(node, key)
    if not c or len(c) < 2 or isinstance(c[1], list):
        return default
    try:
        return cast(c[1].strip('"'))
    except ValueError:
        return default


def numbers(node, key, count=None):
    """Several numeric values: numbers(bg, "color", 3) -> [1.0, 0.8, 0.8]."""
    c = get(node, key)
    if not c:
        return None
    vals = [float(v) for v in c[1:] if not isinstance(v, list)]
    return vals[:count] if count else vals


# ── Building ─────────────────────────────────────────────────────────────────
def fmt(v):
    """Python value -> SuperTux token."""
    if isinstance(v, bool):
        return "#t" if v else "#f"
    if isinstance(v, (int, float)):
        return str(v)
    return '"' + str(v).replace("\\", "\\\\").replace('"', '\\"') + '"'


def prop(key, *values):
    """prop("x", 64) -> ["x", "64"];  prop("name", "main") -> ["name", '"main"']."""
    return [key, *(fmt(v) for v in values)]


def node(name, *items):
    """node("snowball", prop("x", 64), prop("y", 320))"""
    return [name, *items]


def translatable(key, text):
    """(name (_ "text")) — a string the game may translate."""
    return [key, ["_", fmt(text)]]


# ── Writing ──────────────────────────────────────────────────────────────────
def write(n, indent=0):
    """Nested lists -> indented text (one property per line, flat lists inline)."""
    pad = "  " * indent
    if not isinstance(n, list):
        return pad + n
    if all(not isinstance(c, list) for c in n):
        return pad + "(" + " ".join(n) + ")"
    if len(n) == 2 and isinstance(n[1], list) and n[1][:1] == ["_"]:
        return pad + f"({n[0]} {write(n[1])})"          # (name (_ "text")) stays on one line
    head = [c for c in n if not isinstance(c, list)]
    body = [c for c in n if isinstance(c, list)]
    lines = [pad + "(" + " ".join(head)]
    lines += [write(c, indent + 1) for c in body]
    lines.append(pad + ")")
    return "\n".join(lines)
