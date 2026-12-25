"""Read a text save (-force_text_save). Only the requested top-level sections are parsed."""
import re

_TOKEN = re.compile(r'"((?:[^"\\]|\\.)*)"|([{}=])|([^\s{}="]+)')
_SCAN = re.compile(r'"(?:[^"\\]|\\.)*"|[{}]|^(\w+)=', re.M)


def _value(word):
    if word[0] in "-0123456789":
        try:
            return int(word)
        except ValueError:
            try:
                return float(word)
            except ValueError:
                pass
    return word


def parse(text):
    """Parse one block. Blocks with keys become dicts, plain lists become lists.

    A repeated key becomes a Multi list. Loose values next to keys are kept under None.
    """
    root = ([], [])                 # (pairs, loose values)
    stack, cur, key = [], root, None
    pending = None                  # a word that is a key if "=" follows, otherwise a loose value
    for m in _TOKEN.finditer(text):
        sym = m[2]
        if sym == "=":
            key, pending = pending, None
        elif sym == "{":
            if pending is not None:
                cur[1].append(pending)
                pending = None
            stack.append((cur, key))
            cur, key = ([], []), None
        elif sym == "}":
            if pending is not None:
                cur[1].append(pending)
                pending = None
            done = _finish(cur)
            cur, k = stack.pop()
            (cur[0].append((k, done)) if k is not None else cur[1].append(done))
            key = None
        else:
            word = m[1] if m[3] is None else _value(m[3])
            if key is not None:
                cur[0].append((key, word))
                key = None
            else:
                if pending is not None:
                    cur[1].append(pending)
                pending = word
    if pending is not None:
        cur[1].append(pending)
    return _finish(cur)


class Multi(list):
    """Values of a key that occurs more than once in a block."""


def _finish(node):
    pairs, loose = node
    if not pairs:
        return loose
    out = {}
    for k, v in pairs:
        if k not in out:
            out[k] = v
        elif isinstance(out[k], Multi):
            out[k].append(v)
        else:
            out[k] = Multi([out[k], v])
    if loose:
        out[None] = loose
    return out


def many(value):
    """A key's values as a list, whether it occurs once or often."""
    return value if isinstance(value, Multi) else [] if value is None else [value]


class Save:
    def __init__(self, path):
        with open(path, "rb") as f:
            head = f.read(3)
            if head != b"SAV":
                raise ValueError(f"{path}: not an EU5 save")
            f.seek(0)
            self.text = f.read().decode("utf-8", errors="replace")
        if "\nmetadata={" not in self.text[:200]:
            raise ValueError(f"{path}: not a text save; run the game with -force_text_save")
        # Some sections are written without indentation, so depth has to be counted.
        self.sections, depth, start = {}, 0, None
        for m in _SCAN.finditer(self.text):
            sym = m[0]
            if sym == "{":
                depth += 1
            elif sym == "}":
                depth -= 1
                if depth == 0 and start:
                    self.sections.setdefault(start[0], (start[1], m.end()))
                    start = None
            elif m[1] and depth == 0:
                name = m[1]
                if self.text[m.end():m.end() + 1] == "{":
                    start = (name, m.end())
                else:
                    self.sections.setdefault(name, (m.end(), self.text.find("\n", m.end())))

    def __getitem__(self, name):
        a, b = self.sections[name]
        return parse("v=" + self.text[a:b])["v"]

    def raw(self, name):
        a, b = self.sections[name]
        return self.text[a:b]
