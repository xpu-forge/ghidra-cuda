"""How much real p-code a language gives, word by word.

  python3 semcov.py <arch> <ghidra> [lang-arch] [words.jsonl ...]

With no words file it measures the corpus words of <arch>.  Each word that
nvdisasm decodes is counted as:
  undecoded   the language decodes nothing there
  generic     its p-code calls a per-mnemonic user operation (sass_*)
  user op     it calls a named user operation (BitRev, Prmt, AtomicAdd ...),
              as opaque to the decompiler as a generic one
  real        p-code with no user operation
and every load, store, atomic or reduction (by nvdisasm's mnemonic) as
memory-modelled when its p-code has a LOAD or STORE.  Prints a summary and
writes the generic and unmodelled words to $PROBE_WORK/semcov_sm<arch>.json.
"""

from __future__ import annotations

import collections
import json
import re
import sys

import build_arch as BA
import config
import ghd
import model
import nv
import pcode_check as PC

MEMORY = re.compile(r"^U?(LD|ST|ATOM|RED)")


def classify(arch: int, la: int, words: list[int]) -> list[tuple]:
    ref = nv.decode(arch, words)
    got = PC.pcode(f"SASS:LE:64:sm_{la}", arch, words)
    rows = []
    for w, (k, t), (txt, ops) in zip(words, ref, got):
        if k != "ok" or model.reserved(t):
            continue
        base = model.base_mnem(model.strip_guard(t))
        if not ops or txt.startswith("<none>") or "UNKNOWN" in txt:
            cls = "undecoded"
        elif PC.is_generic(ops):
            cls = "generic"
        elif any("CALLOTHER" in o for o in ops):
            cls = "user op"
        else:
            cls = "real"
        mem = None
        if MEMORY.match(base):
            mem = cls in ("real", "user op") and any(
                re.search(r"\b(LOAD|STORE)\b", o) for o in ops
            )
        rows.append((w, t, base, cls, mem))
    return rows


def summary(name: str, rows: list[tuple]) -> dict:
    n = max(1, len(rows))
    c = collections.Counter(r[3] for r in rows)
    mem = [r for r in rows if r[4] is not None]
    good = sum(1 for r in mem if r[4])
    gen = collections.Counter(r[2] for r in rows if r[3] == "generic")
    print(
        f"{name}: {len(rows)} words: real {100 * c['real'] / n:.2f}%, "
        f"generic {100 * c['generic'] / n:.2f}%, user op {100 * c['user op'] / n:.2f}%, "
        f"undecoded {100 * c['undecoded'] / n:.2f}%; "
        f"memory instructions modelled {good} of {len(mem)}"
    )
    print(f"  generic by mnemonic: {gen.most_common(12)}")
    return {
        "counts": dict(c),
        "memory": [good, len(mem)],
        "generic": [(hex(r[0]), r[1]) for r in rows if r[3] == "generic"],
        "unmodelled": [(hex(r[0]), r[1]) for r in rows if r[4] is False],
    }


def main() -> None:
    arch, g = int(sys.argv[1]), sys.argv[2]
    la = int(sys.argv[3]) if len(sys.argv) > 3 else arch
    ghd.GHIDRA = __import__("pathlib").Path(g)
    sets = []
    for wf in sys.argv[4:]:
        recs = [json.loads(ln) for ln in open(wf)]
        ws = sorted(
            {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        )
        sets.append((wf.rsplit("/", 1)[-1], ws))
    if not sets:
        sets.append(("corpus", list(BA.corpus_words(arch))))
    out = {}
    for name, ws in sets:
        out[name] = summary(
            f"sm_{arch} (sm_{la} language) {name}", classify(arch, la, ws)
        )
    (config.WORK / f"semcov_sm{arch}.json").write_text(json.dumps(out, indent=0))


if __name__ == "__main__":
    main()
