"""Carry the hand-written grammar's p-code onto generated constructors.

For a generated form, sample words are decoded by the hand-written language.
Where its rendering is exact against nvdisasm, the root constructor Ghidra
used is the semantic source: its body is copied, with each displayed operand
symbol rebound to the generated operand sub-table at the same position.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

HDR = re.compile(r"^:(.*?)\s+is\s+(.*)$", re.S)


@dataclass
class HwCtor:
    file: str
    line: int
    display: str
    pattern: str
    body: str
    operands: list[list[str]]  # symbols per displayed operand


def _symbols(s: str) -> list[str]:
    s = re.sub(r'"[^"]*"', " ", s)
    return [t for t in re.findall(r"[A-Za-z_][A-Za-z0-9_.]*", s)]


def parse_file(path: Path) -> dict[int, HwCtor]:
    """Root constructors (lines starting with ':') keyed by line number."""
    lines = path.read_text(errors="replace").splitlines()
    out = {}
    i = 0
    while i < len(lines):
        if lines[i].startswith(":"):
            start = i
            buf = []
            depth = 0
            seen_brace = False
            while i < len(lines):
                ln = re.sub(r"#.*$", "", lines[i])
                buf.append(ln)
                depth += ln.count("{") - ln.count("}")
                if "{" in ln:
                    seen_brace = True
                i += 1
                if seen_brace and depth == 0:
                    break
            text = "\n".join(buf)
            head, _, rest = text.partition("{")
            body = rest.rsplit("}", 1)[0]
            m = HDR.match(head.strip())
            if not m:
                continue
            disp, pat = m.group(1), m.group(2)
            mn, _, ops = disp.strip().partition(" ")
            opers = _split_top(ops)
            out[start + 1] = HwCtor(
                path.name, start + 1, disp, pat, body, [_symbols(o) for o in opers]
            )
        else:
            i += 1
    return out


def _split_top(s: str) -> list[str]:
    out, cur, depth = [], "", 0
    for ch in s:
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur)
    return out


FIELD = re.compile(
    r"^[ \t]*(\w+)[ \t]*=[ \t]*\((\d+),[ \t]*(\d+)\)[ \t]*(signed)?", re.M
)
TOKEN = re.compile(r"^define token (\w+)\s*\((\d+)\)(.*?);", re.M | re.S)
ATTACH = re.compile(
    r"^attach (variables|names|values)\s*\[([^\]]*)\]\s*\[([^\]]*)\]\s*;", re.M
)


class Library:
    def __init__(self, langdir: Path, files: list[str], base: str | None = None):
        self.by_loc: dict[str, HwCtor] = {}
        for f in files:
            for ln, c in parse_file(langdir / f).items():
                self.by_loc[f"{f}:{ln}"] = c
        # token fields and attaches of the hand-written grammar, so a body
        # that needs a field of another token than the generated layer's can
        # be given an alias of that field in the generated token
        self.fields: dict[str, tuple] = {}  # name -> (token, lo, hi, signed)
        self.attach: dict[str, tuple] = {}  # name -> (kind, list text)
        self.tables: dict[str, list[str]] = {}  # sub-table -> its patterns
        self.table_text: dict[str, list[str]] = {}  # sub-table -> its constructors
        for f in ([base] if base else []) + files:
            text = re.sub(
                r"#.*$", "", (langdir / f).read_text(errors="replace"), flags=re.M
            )
            for tok, _bits, body in TOKEN.findall(text):
                for name, lo, hi, sg in FIELD.findall(body):
                    self.fields[name] = (tok, int(lo), int(hi), bool(sg))
            for kind, names, lst in ATTACH.findall(text):
                for n in names.split():
                    self.attach[n] = (kind, " ".join(lst.split()))
            for m in re.finditer(
                r"^(\w+):(.*?)\bis\b(.*?)\{(.*?)\}", text, re.M | re.S
            ):
                self.tables.setdefault(m.group(1), []).append(m.group(3))
                self.table_text.setdefault(m.group(1), []).append(m.group(0))
        # a sub-table of another token that is the same table as one of the
        # main token's (the float file's own copy of the predicate guard)
        self.same: dict[str, dict[str, str]] = {}

    def _shape(self, table: str) -> tuple:
        """A table's constructors with fields replaced by their bits and
        attaches, so copies over different tokens compare equal."""

        def f(m):
            x = m.group(0)
            if x == table:
                return "@T"
            if x in self.fields:
                _t, lo, hi, sg = self.fields[x]
                return f"@F({lo},{hi},{sg},{self.attach.get(x)})"
            return x

        return tuple(
            sorted(
                re.sub(r"\s+", " ", re.sub(r"[A-Za-z_]\w*", f, c)).strip()
                for c in self.table_text.get(table, [])
            )
        )

    def equivalent_table(self, sym: str, main: str) -> str | None:
        """A main-token table that is the same table as foreign sym."""
        if main not in self.same:
            self.same[main] = {}
            for t in self.table_text:
                if not self._foreign(t, main):
                    self.same[main].setdefault(self._shape(t), t)
        return self.same[main].get(self._shape(sym))

    def _foreign(self, sym: str, main: str, depth: int = 0) -> bool:
        """Whether sym (a field or sub-table) needs a token other than main."""
        if sym in self.fields:
            return self.fields[sym][0] != main
        if depth > 4 or sym not in self.tables:
            return False
        ids = set(re.findall(r"[A-Za-z_]\w*", " ".join(self.tables[sym])))
        return any(self._foreign(x, main, depth + 1) for x in ids - {sym})

    def _alias(self, x: str, prefix: str, defs: dict) -> str:
        """An alias in the main token of foreign field x."""
        _tok, lo, hi, sg = self.fields[x]
        a = f"{prefix}hw_{x}"
        at = self.attach.get(x)
        defs[a] = (
            f"    {a} = ({lo},{hi})" + (" signed" if sg else ""),
            f"attach {at[0]} [ {a} ] [ {at[1]} ];" if at else None,
        )
        return a

    def _clone(self, t: str, main: str, prefix: str, defs: dict, clones: dict, depth=0):
        """A copy of foreign sub-table t over the main token: its foreign
        fields become aliases and its foreign sub-tables copies of their own
        (or the main token's identical table).  Copies are added to clones
        (name -> constructor lines) after the copies they use."""
        same = self.equivalent_table(t, main)
        if same is not None:
            return same
        name = f"{prefix}hw_{t}"
        if name in clones or depth > 6:
            return name if name in clones else None
        ren = {}
        ids = set()
        for c in self.table_text[t]:
            ids |= set(re.findall(r"[A-Za-z_]\w*", re.sub(r'"[^"]*"', " ", c)))
        for x in sorted(ids - {t}):
            if x in self.fields and self.fields[x][0] != main:
                ren[x] = self._alias(x, prefix, defs)
            elif x in self.table_text and self._foreign(x, main):
                y = self._clone(x, main, prefix, defs, clones, depth + 1)
                if y is None:
                    return None
                ren[x] = y
        ren[t] = name
        lines = []
        for c in self.table_text[t]:
            parts = re.split(r'("[^"]*")', c)
            for i in range(0, len(parts), 2):
                parts[i] = re.sub(
                    r"[A-Za-z_]\w*", lambda m: ren.get(m.group(0), m.group(0)), parts[i]
                )
            lines.append("".join(parts))
        clones[name] = lines
        return name

    def alias_foreign(self, body: str, extra: list[str], main: str, prefix: str):
        """Rename extra fields and sub-tables of another token to aliases or
        copies in token main.  Returns (body, extra, {alias: (definition,
        attach or None)}, {copy: constructor lines}), or None when a sub-table
        cannot be copied."""
        defs: dict = {}
        clones: dict = {}
        out = []
        for x in extra:
            y = x
            if x in self.fields and self.fields[x][0] != main:
                y = self._alias(x, prefix, defs)
            elif self._foreign(x, main):
                y = self._clone(x, main, prefix, defs, clones)
                if y is None:
                    return None
            if y != x:
                body = re.sub(
                    rf"(?<![A-Za-z0-9_]){re.escape(x)}(?![A-Za-z0-9_])", y, body
                )
            if y not in out:
                out.append(y)
        return body, out, defs, clones

    def rebind(
        self, loc: str, optabs: list[str], keep: bool = False
    ) -> tuple[str, list[str]] | None:
        """Body with displayed operand symbols renamed; plus extra pattern
        symbols the body needs.  None if operand counts disagree.

        With keep the body reads the hand-written operand sub-tables
        themselves (which may export a modified value: -|R|, R.H1, !P), and
        they come with the pattern; the generated tables only display."""
        c = self.by_loc.get(loc)
        if c is None:
            return None
        if len(c.operands) != len(optabs):
            return None
        if keep:
            used = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c.body))
            pat_syms = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c.pattern))
            return c.body, sorted((used & pat_syms) - {"pred_exec", "build"})
        ren = {}
        for syms, t in zip(c.operands, optabs):
            if not syms:
                continue
            # the operand's principal symbol is its last one (prefix tables come first: p3a_cpredc^rs1)
            ren[syms[-1]] = t
            for s_ in syms[:-1]:
                ren.setdefault(s_, None)
        body = c.body
        for a, b in sorted(ren.items(), key=lambda kv: -len(kv[0])):
            if b is not None:
                body = re.sub(
                    rf"(?<![A-Za-z0-9_]){re.escape(a)}(?![A-Za-z0-9_])", b, body
                )
        # symbols still referenced that are not displayed: they must come with the pattern
        used = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", body))
        pat_syms = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", c.pattern))
        extra = sorted((used & pat_syms) - set(ren) - {"pred_exec", "build"})
        dropped = [
            s_
            for s_, b in ren.items()
            if b is None
            and re.search(rf"(?<![A-Za-z0-9_]){re.escape(s_)}(?![A-Za-z0-9_])", body)
        ]
        if dropped:
            return None
        return body, extra

    def copy_root(self, loc: str, main: str, prefix: str):
        """A hand-written root's whole pattern and body, for a copy of a
        generated form restricted to the words that root decodes (the copy
        is more specific, so it takes them; its semantics are the root's).
        Returns (pattern, body, extra, aliases, sub-table copies) or None."""
        c = self.by_loc.get(loc)
        if c is None:
            return None
        sep = "\u0000"
        ids = set(re.findall(r"[A-Za-z_]\w*", re.sub(r'"[^"]*"', " ", c.pattern)))
        syms = sorted(x for x in ids if x in self.fields or x in self.table_text)
        a = self.alias_foreign(c.body + sep + c.pattern, syms, main, prefix)
        if a is None:
            return None
        body, pat = a[0].split(sep, 1)
        # the generated form already carries the guard
        pat = re.sub(
            r"(?<![A-Za-z0-9_])pred_exec\s*&\s*|\s*&\s*pred_exec(?![A-Za-z0-9_])",
            "",
            pat,
        )
        if re.search(r"(?<![A-Za-z0-9_])pred_exec(?![A-Za-z0-9_])", pat):
            return None
        return " ".join(pat.split()), body, [], a[2], a[3]
