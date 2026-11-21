"""Drop generated constructors that render an observed word wrongly.

  python3 drop_wrong_text.py <arch>

Run after build_merged.py, in its environment (PROBE_WORK, GHIDRA_INSTALL_DIR,
PROBE_NVDISASM).  A form whose model printed part of its seed's text as a
literal, with no constraint on the bits behind it, wins words that print
something else there (sm_89: a CCTL.PF1 [RZ] form takes CCTL.RS [RZ]).  For
each word the build's last check (check_merged_sm<arch>.json) found
different, the generated constructor that decodes it is removed, and the
removal kept only if the language still compiles and no checked word renders
worse: wrong text never ships, an undecoded word may.

A word nothing decodes is taken by a constructor whose sub-tables then fail
(sm_80: a piece of an observed IMAD.WIDE.U32.X form, pinned to IDP's opcode,
claims IDP.2A.HI words); the constructors whose fixed fields match such a
word and whose mnemonic differs from nvdisasm's are removed the same way.
"""

from __future__ import annotations

import collections
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build_arch as BA  # noqa: E402
import config  # noqa: E402
import ctors as CT  # noqa: E402
import gcheck  # noqa: E402

GOOD = ("exact", "exact_float_as_bits", "exact_text_operand_count_differs")


def blocks(text: str) -> dict[int, tuple[int, int]]:
    """constructor line (1-based) -> [start, end) of its lines, comment
    included."""
    lines = text.split("\n")
    out, i = {}, 0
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
        start = i - 1 if i and lines[i - 1].startswith("# ") else i
        out[i + 1] = (start, j)
        i = j
    return out


def _field(w: int, f: str) -> bool:
    lo, hi, v = map(int, re.match(r"pf_(\d+)_(\d+)=(\d+)$", f).groups())
    return (w >> lo) & ((1 << (hi - lo + 1)) - 1) == v


def claimants(text: str, words: list[int], nvtext: dict[int, str]) -> list[int]:
    """Lines of the constructors whose fixed fields match one of `words` and
    whose literal mnemonic is not nvdisasm's for it."""
    out = []
    for k, ln in enumerate(text.split("\n"), 1):
        m = re.match(r'^:"([A-Z0-9_]+)', ln)
        if not m or " is " not in ln:
            continue
        top = re.sub(r"\([^()]*\)", "", ln.split("{", 1)[0].split(" is ", 1)[1])
        cons = re.findall(r"\bpf_\d+_\d+=\d+", top)
        if not cons:
            continue
        mn = m.group(1).split(".")[0]
        for w in words:
            nmn = re.sub(r"^@!?U?P\w+\s+", "", nvtext[w]).split()[0].split(".")[0]
            if nmn != mn and all(_field(w, c) for c in cons):
                out.append(k)
                break
    return out


def main(arch: int) -> None:
    L = BA.L
    sinc = L / f"sass_gen_sm{arch}.sinc"
    spec = L / f"sass_merged_sm{arch}.slaspec"
    lid = f"SASS:LE:64:merged_sm{arch}"
    rows = json.load(open(config.WORK / f"check_merged_sm{arch}.json"))
    words = sorted({int(r[0], 16) for r in rows})

    def score() -> dict[int, str]:
        return {int(w): v for w, _t, _g, v in gcheck.check(lid, arch, words)}

    def compile_() -> str:
        p = subprocess.run(
            [str(BA.G / "support" / "sleigh"), spec.name],
            cwd=L,
            capture_output=True,
            text=True,
        )
        return "\n".join(
            ln
            for ln in (p.stdout + p.stderr).splitlines()
            if re.search(r"^Error|ERROR", ln)
        )

    nvtext = {int(r[0], 16): r[1] for r in rows}
    base = score()
    print(f"sm_{arch}: {dict(collections.Counter(base.values()))}")
    for _ in range(8):
        diff = [w for w, v in base.items() if v == "diff"]
        none = [w for w, v in base.items() if v == "none" and nvtext.get(w)]
        if not diff and not none:
            break
        owners = collections.Counter()
        for w, (_txt, locs) in zip(diff, CT.ctors(lid, arch, diff)):
            if locs and locs[0].startswith(sinc.name + ":"):
                owners[int(locs[0].split(":")[1])] += 1
        for ln in claimants(sinc.read_text(), none, nvtext):
            owners[ln] += 1
        if not owners:
            break
        changed = False
        for ln, n in owners.most_common():
            text = sinc.read_text()
            at = blocks(text).get(ln)
            if at is None:
                continue
            lines = text.split("\n")
            tag = lines[at[0]][:100]
            sinc.write_text("\n".join(lines[: at[0]] + lines[at[1] :]))
            errs = compile_()
            now = score() if not errs else {}
            worse = (
                [w for w, v in base.items() if v in GOOD and now.get(w) not in GOOD]
                if now
                else ["compile"]
            )
            fixed = sum(
                1
                for w, v in base.items()
                if v in ("diff", "none") and now.get(w) in GOOD
            ) + sum(1 for w, v in base.items() if v == "diff" and now.get(w) == "none")
            if worse or not fixed:
                sinc.write_text(text)
                compile_()
                print(f"  kept {tag} ({n} words; {len(worse)} would get worse)")
                continue
            print(f"  dropped {tag}: {fixed} words no longer wrong")
            base, changed = now, True
            break  # line numbers moved: find the owners again
        if not changed:
            break
    print(f"sm_{arch}: {dict(collections.Counter(base.values()))}")


if __name__ == "__main__":
    main(int(sys.argv[1]))
