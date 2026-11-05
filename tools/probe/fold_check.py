"""Keep only the folds that change nothing.

  python3 fold_check.py <arch>

Run after build_merged.py with PROBE_FOLD, in its environment.  Every word
the build checked (check_merged_sm<arch>.json) is decoded with the unfolded
grammar (sass_gen_sm<arch>.unfolded) and the folded one.  A parent whose
words render worse against nvdisasm, or whose p-code acts differently, goes
on the skip list ($PROBE_WORK/fold_skip_sass_gen_sm<arch>.txt) and the fold
is redone, until nothing differs.  A word the unfolded grammar left generic
may take the parent's body only where that body acts like the hand-written
language's.
"""

from __future__ import annotations

import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import build_arch as BA  # noqa: E402
import config  # noqa: E402
import ctors as CT  # noqa: E402
import fold as F  # noqa: E402
import gcheck  # noqa: E402
import pcode_check as PC  # noqa: E402

GOOD = ("exact", "exact_float_as_bits", "exact_text_operand_count_differs")


def main(arch: int) -> None:
    rows = json.load(open(config.WORK / f"check_merged_sm{arch}.json"))
    settle_folds(arch, sorted({int(r[0], 16) for r in rows}))


def settle_folds(arch: int, words: list[int]) -> set:
    """Fold, compare with the unfolded grammar on `words`, skip the parents
    whose words change, until none do; leaves the folded grammar compiled
    and returns the skip list."""
    L = BA.L
    sinc = L / f"sass_gen_sm{arch}.sinc"
    unf = L / f"sass_gen_sm{arch}.unfolded"
    spec = L / f"sass_merged_sm{arch}.slaspec"
    lid = f"SASS:LE:64:merged_sm{arch}"
    skipf = config.WORK / f"fold_skip_sass_gen_sm{arch}.txt"
    regex = os.environ.get("PROBE_FOLD", r"^U?IMAD")
    if not unf.exists():
        unf.write_text(sinc.read_text())
    text_u = unf.read_text()

    def compile_() -> None:
        p = subprocess.run(
            [str(BA.G / "support" / "sleigh"), spec.name], cwd=L, capture_output=True, text=True
        )
        errs = [ln for ln in (p.stdout + p.stderr).splitlines() if re.search(r"^ERROR|^Error", ln)]
        if errs:
            raise SystemExit("\n".join(errs[:5]))

    def fold_compiled(skip: set) -> tuple[str, int, dict]:
        """The folded text, compiled; folds that do not compile are skipped."""
        for _ in range(12):
            text_f, n = F.fold_text(text_u, regex, skip)
            mapping = dict(F.LAST)
            sinc.write_text(text_f)
            p = subprocess.run(
                [str(BA.G / "support" / "sleigh"), spec.name], cwd=L, capture_output=True, text=True
            )
            out = p.stdout + p.stderr
            if not re.search(r"^ERROR|^Error", out, re.M):
                return text_f, n, mapping
            par, traced = F.parents_at(text_f, [int(x) for x in re.findall(rf"{sinc.name}:(\d+)", out)])
            if not par or not traced:
                raise SystemExit("folded grammar does not compile:\n" + out[-1500:])
            skip |= par
        raise SystemExit("folds still do not compile after 12 rounds")

    def measure():
        txt = {r[0]: r for r in gcheck.check(lid, arch, words)}
        pc = dict(zip(words, PC.pcode(lid, arch, words)))
        own = dict(zip(words, CT.ctors(lid, arch, words)))
        return txt, pc, own

    def tag_at(text: str) -> dict[int, str]:
        out = {}
        for k, ln in enumerate(text.split("\n"), 1):
            m = re.match(r"^# (\S+): ", ln)
            if m:
                out[k + 1] = m.group(1)
        return out

    folded_now = sinc.read_text()
    sinc.write_text(text_u)
    try:
        compile_()
    except SystemExit:
        # the build resolved its clashes on the folded grammar, so the
        # unfolded one may not compile: no baseline, the folded grammar stays
        # and the build's own checks judge it
        sinc.write_text(folded_now)
        compile_()
        print(f"sm_{arch}: the unfolded grammar does not compile; folds kept as built")
        return set(skipf.read_text().split()) if skipf.exists() else set()
    a_txt, a_pc, a_own = measure()
    a_tags = tag_at(text_u)
    hw = dict(zip(words, PC.pcode(f"SASS:LE:64:sm_{arch}", arch, words)))
    skip = set(skipf.read_text().split()) if skipf.exists() else set()
    for it in range(8):
        text_f, n, mapping = fold_compiled(skip)
        b_txt, b_pc, b_own = measure()
        b_tags = tag_at(text_f)
        special = PC.special_offsets([o for _, o in a_pc.values()] + [o for _, o in b_pc.values()])
        blame = collections.Counter()
        for w in words:
            ta, tb = a_txt.get(w), b_txt.get(w)
            worse = ta is not None and ta[3] in GOOD and (tb is None or tb[3] not in GOOD)
            if not worse:
                oa, ob = a_pc[w][1], b_pc[w][1]
                if oa != ob and not PC.equivalent(oa, ob, special)[0]:
                    # generic before: the new body must act like the hand-written one
                    worse = not (PC.is_generic(oa) and not PC.is_generic(ob)
                                 and PC.equivalent(ob, hw[w][1], special)[0])
            if not worse:
                continue
            for own, tags in ((a_own[w], a_tags), (b_own[w], b_tags)):
                locs = own[1]
                if locs and locs[0].startswith(sinc.name + ":"):
                    t = tags.get(int(locs[0].split(":")[1]))
                    if t in mapping:
                        blame[mapping[t]] += 1
                    elif t in set(mapping.values()):
                        blame[t] += 1
        print(f"round {it}: {n} folded, {len(skip)} parents skipped, {sum(blame.values())} word blames")
        if not blame:
            break
        skip |= set(blame)
    else:
        raise SystemExit("folds still change words after 8 rounds")
    skipf.write_text("\n".join(sorted(skip)) + "\n")
    print(f"sm_{arch}: {len(skip)} parents left unfolded")
    return skip


if __name__ == "__main__":
    main(int(sys.argv[1]))
