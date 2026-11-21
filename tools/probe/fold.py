"""Fold value aliases into their parent form, so the decision tree stops
splitting on the values that name them.

A form's children for special values of a number (numeric_aliases: IMAD.SHL
for a power-of-two multiplier with RZ addend, IMAD.MOV, IMAD.IADD) each pin
every bit of the number.  In the root table that makes SLEIGH's decision tree
split on those bits, and every other form of the opcode is copied into each
leaf: on sm_80 345 IMAD/UIMAD alias constructors cost 3.9 MiB of the .sla.

fold_text moves them under their parent:
  * a descendant whose mnemonic only adds tokens (IMAD.SHL against IMAD) and
    whose pattern only pins fields becomes one constructor of a suffix table
    sfx<n>_<parent>, which also has an empty default; the parent prints
    "<base>"^sfx<n>_<parent> and its pattern no longer involves the values;
  * a descendant printing the same mnemonic as its parent (a special value
    split off for another piece's sake) is left to the parent.
Folded words take the parent's body and operand tables.  fold_check.py
compares every checked word with the unfolded grammar and adds to the skip
list each parent whose words render or act differently."""

from __future__ import annotations

import collections
import re

LAST: dict[str, str] = {}  # folded child tag -> parent tag, of the last fold_text
TABLES: dict[str, str] = {}  # suffix table -> parent tag, of the last fold_text
PINS: dict[str, set[str]] = (
    {}
)  # folded child tag -> the fields it fixed, pf_<lo>_<hi>=<v>
CAND: dict[str, str] = {}  # child tag -> parent, folded or left by the skip list


def parents_at(text: str, lines_: list[int]) -> tuple[set[str], bool]:
    """The fold parents behind error lines of a folded grammar, and whether
    every line was traced to one."""
    ls = text.split("\n")
    out, all_found = set(), True
    for n in lines_:
        ln = ls[n - 1] if 0 < n <= len(ls) else ""
        m = re.match(r"^(sfx\d+_\w+):", ln) or re.search(r"\^(sfx\d+_\w+)", ln)
        if m and m.group(1) in TABLES:
            out.add(TABLES[m.group(1)])
            continue
        c = re.match(r"^# (\S+): ", ls[n - 2]) if n >= 2 else None
        if c and c.group(1) in set(LAST.values()):
            out.add(c.group(1))
            continue
        all_found = False
    return out, all_found


def _ctors(lines: list[str]) -> dict[str, tuple[int, int, str]]:
    out = {}
    i = 0
    while i < len(lines):
        if not lines[i].startswith(":"):
            i += 1
            continue
        j, depth = i, 0
        while j < len(lines):
            code = re.sub(r'"[^"]*"', "", lines[j].split("#", 1)[0])
            depth += code.count("{") - code.count("}")
            j += 1
            if depth <= 0 and "{" in "".join(lines[i:j]):
                break
        m = re.match(r"^# (\S+): (.*)$", lines[i - 1]) if i else None
        if m:
            out[m.group(1)] = (i, j, m.group(2))
        i = j
    return out


def _parse(line: str):
    head = line.split("{", 1)[0]
    disp, pat = head[1:].split(" is ", 1)
    mn, _, ops = disp.partition(" ")
    top = re.sub(r"\([^()]*\)", "", pat)
    return (
        mn,
        ops.strip(),
        set(re.findall(r"\bpf_\d+_\d+=\d+", top)),
        re.findall(r"\b(pt_\w+)\b", top),
    )


def _ancestors(tag: str, ctors) -> list[str]:
    """Proper ancestors, nearest first: X.n -> X, X!n -> X, and a piece of a
    child X.n[k] -> the same piece of the parent X[k]."""
    out = []
    t = tag
    while True:
        m = re.match(r"^(.*)(?:\.\d+|!\d+)$", t)
        if m:
            t = m.group(1)
        else:
            m = re.match(r"^(.*)\.\d+((?:\[[^\]]*\])+)$", t)
            if not m:
                return out
            t = m.group(1) + m.group(2)
        if t in ctors:
            out.append(t)


def fold_text(
    text: str, mnemonics: str, skip: set[str] | None = None
) -> tuple[str, int]:
    """The folded grammar text and the number of constructors folded.  The
    skip list names parents left unfolded, or single children left out of
    their parent's fold."""
    skip = skip or set()
    MN = re.compile(mnemonics)
    lines = text.split("\n")
    tabcons = collections.defaultdict(list)
    for ln in lines:
        mt = re.match(r"^(pt_\w+):.* is (.*?)\{", ln)
        if mt:
            tabcons[mt.group(1)].append(re.sub(r"\([^()]*\)", "", mt.group(2)))

    # the bits each table reads: a field pf_<lo>_<hi>[_suffix] in its constructors
    tabbits = collections.defaultdict(set)
    tabrefs = collections.defaultdict(set)
    for ln in lines:
        mt = re.match(r"^(pt_\w+):", ln)
        if mt:
            head_ = ln.split("{", 1)[0]
            for a_, b_ in re.findall(r"\bpf_(\d+)_(\d+)", head_):
                tabbits[mt.group(1)] |= set(range(int(a_), int(b_) + 1))
            tabrefs[mt.group(1)] |= set(
                re.findall(r"\b(pt_\w+)\b", head_[len(mt.group(0)) :])
            )

    def allbits(t, seen=None):
        seen = seen if seen is not None else set()
        if t in seen:
            return set()
        seen.add(t)
        out = set(tabbits.get(t, ()))
        for r in tabrefs.get(t, ()):
            out |= allbits(r, seen)
        return out

    def pins(table):
        cs = tabcons.get(table)
        if not cs or len(cs) != 1:
            return None
        return set(re.findall(r"\bpf_\d+_\d+=\d+", cs[0]))

    ctors = _ctors(lines)

    def mods(t):
        return t.split()[0].split(".")[1:]

    def qualifies(tag, ptag):
        i, _j, text_ = ctors[tag]
        pi, _pj, ptext = ctors[ptag]
        cm, pm = mods(text_), mods(ptext)
        if text_.split()[0].split(".")[0] != ptext.split()[0].split(".")[0]:
            return None
        extra = [t for t in cm if t not in pm]
        if [t for t in pm if t not in cm]:
            return None
        if not extra and text_.split()[0] != ptext.split()[0]:
            return None
        cmn, cops, ccons, ctabs = _parse(lines[i])
        _pmn, pops, pcons, ptabs = _parse(lines[pi])
        if len(cops.split(",")) != len(pops.split(",")) or not pcons <= ccons:
            return None
        pat = set(ccons - pcons)
        for t in set(ctabs) - set(ptabs):
            p = pins(t)
            if p is None:
                if t in cops or t in cmn:
                    continue  # a display table: the parent's prints the word
                return None
            pat |= p
        if not pat:
            return None
        # a value alias pins only bits of the parent's operands (the number,
        # a register printed as RZ); a child pinning a modifier is another form
        opbits = set()
        for t in re.findall(r"\b(pt_\w+)\b", pops):
            opbits |= allbits(t)
        for c in pat:
            a_, b_ = map(int, re.match(r"pf_(\d+)_(\d+)=", c).groups())
            if not set(range(a_, b_ + 1)) <= opbits:
                return None
        return (("." + ".".join(extra)) if extra else ""), pat | ccons

    fold = collections.defaultdict(list)
    PINS.clear()
    CAND.clear()
    for tag, (_i, _j, text_) in ctors.items():
        if not MN.match(text_):
            continue
        for ptag in reversed(_ancestors(tag, ctors)):  # highest ancestor first
            if ptag in skip:
                continue
            q = qualifies(tag, ptag)
            if q:
                CAND[tag] = ptag
                if tag in skip:
                    break  # a child the skip list leaves unfolded
                fold[ptag].append((tag, q[0], q[1] - _parse(lines[ctors[ptag][0]])[2]))
                PINS[tag] = q[1]
                break
    folded = {t for kids in fold.values() for t, _s, _p in kids}
    for ptag in [p for p in fold if p in folded]:
        del fold[ptag]
    LAST.clear()
    TABLES.clear()

    out = list(lines)
    drop: set[int] = set()
    tables: list[str] = []
    n_folded = 0
    for n, (ptag, kids) in enumerate(sorted(fold.items())):
        pi = ctors[ptag][0]
        base = re.match(r'^:("[A-Z0-9_]+")', out[pi])
        named = [(sfx, pat) for _t, sfx, pat in kids if sfx]
        if named and not base:
            continue
        for tag, _sfx, _pat in kids:
            i, j, _ = ctors[tag]
            drop.update(range(i - 1, j))
            n_folded += 1
            LAST[tag] = ptag
        if not named:
            continue  # only same-text pieces: the parent takes their words
        name = f"sfx{n}_" + re.sub(r"\W", "_", ptag)
        TABLES[name] = ptag
        out[pi] = ":" + base.group(1) + "^" + name + out[pi][1 + len(base.group(1)) :]
        head, body = out[pi].split("{", 1)
        out[pi] = head.rstrip() + f" & {name} {{" + body
        seen = set()
        for sfx, pat in named:
            key = (sfx, frozenset(pat))
            if key not in seen:
                seen.add(key)
                tables.append(f'{name}: "{sfx}" is ' + " & ".join(sorted(pat)) + " { }")
        tables.append(f'{name}: "" is epsilon {{ }}')
    for t in [t for t in PINS if t not in LAST]:
        del PINS[t]
    res = [ln for k, ln in enumerate(out) if k not in drop]
    first = next((k for k, ln in enumerate(res) if ln.startswith(":")), len(res))
    if first and res[first - 1].startswith("# "):
        first -= 1  # above the first constructor's comment, which names it
    res = res[:first] + tables + [""] + res[first:]
    return "\n".join(res), n_folded
