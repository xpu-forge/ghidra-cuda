"""Settle the installed generated constructors after the group patches.

  python3 settle_installed.py <languages dir>

A patch that adds a constraint (pf_a_b=v) to a constructor whose body reads
the same raw field as an operand gives a pattern SLEIGH rejects ("constraining
currently undefined operand").  Each such constructor gets the treatment the
emitter gives its own (Emitter._settle_fields): the field is that constant in
every word the constructor matches, so the body reads the constant.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from emit import Emitter  # noqa: E402


def settle_text(text: str) -> tuple[str, int]:
    lines = text.split("\n")
    out, i, n = [], 0, 0
    while i < len(lines):
        ln = lines[i]
        if not ln.startswith(":"):
            out.append(ln)
            i += 1
            continue
        # the constructor runs to the line that closes its body
        j, depth = i, 0
        while j < len(lines):
            code = re.sub(r'"[^"]*"', "", lines[j].split("#", 1)[0])
            depth += code.count("{") - code.count("}")
            j += 1
            if depth <= 0 and "{" in "".join(lines[i:j]):
                break
        ctor = "\n".join(lines[i:j])
        new = Emitter._settle_fields(ctor)
        n += new != ctor
        out.append(new)
        i = j
    return "\n".join(out), n


def main(dst: Path) -> None:
    total = 0
    for p in sorted(dst.glob("sass_gen_sm*.sinc")):
        s = p.read_text()
        s2, n = settle_text(s)
        if n:
            p.write_text(s2)
            total += n
    print(f"{total} constructors settled")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
