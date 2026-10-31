"""Carry verified models from one architecture to a close relative.

  python3 transfer.py <src-arch> <dst-arch> [models.pkl] [limit]

sm_86, sm_87 and sm_89 decode most words exactly as sm_80 does, so probing
them from scratch repeats work.  Each source model is re-targeted: its seed
must render the same on the destination, bits it ignored are flipped again
(newer architectures print some of them, e.g. a trailing `?PMn`), and the
whole tree is verified against the destination's nvdisasm.  A class whose
models all pass keeps them (plus alternate forms for seed words they cannot
decode); every other class is probed afresh.  The output is
models_sm<dst>.pkl, as batch.py would write it.
"""

from __future__ import annotations

import collections
import copy
import os
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, ".")
import batch  # noqa: E402
import config  # noqa: E402
import model  # noqa: E402
import nv  # noqa: E402

SCHED = range(105, 122)


def retarget(m: model.Model, arch: int) -> bool:
    """Re-point m (and its children) at arch; False if it cannot be reused."""
    m.arch = arch
    k, t = nv.decode(arch, [m.seed])[0]
    if k != "ok" or model.canon(t) != model.canon(m.text):
        return False
    free = [b for b in m.ignored if b not in SCHED]
    res = nv.decode(arch, [m.seed ^ (1 << b) for b in free])
    live = []
    for b, (k, t) in zip(free, res):
        if k != "ok":
            return False
        if "?PM" in t and "?PM" not in m.text:
            # hint bits 102-103 (a trailing ?PMn on sm_86 and later):
            # compilers never set them, so they are held at the seed's 0
            m.fixed[b] = (m.seed >> b) & 1
            m.ignored = [x for x in m.ignored if x != b]
            continue
        if model.canon(t) != model.canon(m.text):
            live.append(b)
    if live:
        if len(live) > 4:
            return False
        g = model.Group(bits=sorted(live))
        model.enumerate_group(m, g)
        if g.rejected or len(g.segments) != 1 or getattr(g, "exceptions", None):
            return False
        g.slot = 99  # type: ignore[attr-defined]  # printed after anything else at that gap
        m.groups.append(g)
        m.ignored = [b for b in m.ignored if b not in live]
        m.notes.append(f"sm_{arch}: ignored bits {live} print text")
    return all(retarget(c, arch) for c in m.children)


def reuse(m: model.Model, arch: int) -> bool:
    """m (and its alternate forms) retargeted and verified on arch."""
    try:
        ok = retarget(m, arch) and not model.needs_reprobe(m)
        if ok:
            model.numeric_aliases(m)
            ok = not model.exactness_failures(model.verify(m, 96))
    except Exception:  # noqa: S112 - fall back to probing afresh
        return False
    return ok


def one(args):
    arch, cls, ws, src = args
    out = []
    for c, m in src:
        m = copy.deepcopy(m)
        alts = [a for a in getattr(m, "alternates", []) if reuse(a, arch)]
        if not reuse(m, arch):
            break
        m.alternates = alts
        out.append((c, m, 0, [], None))
    else:
        if out:
            # seed words none of the reused forms takes get forms of their own
            ms = [r[1] for r in out]
            ms[0].alternates = list(ms[0].alternates) + batch.alternates(
                arch, ws, ms[0], others=ms[1:] + [a for x in ms for a in x.alternates]
            )
            return out
    return [batch.one((arch, cls, ws))]


def main(src: int, dst: int, pkl: str | None = None, only: int = 0) -> None:
    # models_sm*.pkl are written by batch.py into PROBE_WORK
    R = pickle.load(open(config.WORK / (pkl or f"models_sm{src}.pkl"), "rb"))
    by = collections.defaultdict(list)
    for c, m, nb, _bad, _err in R:
        if m is not None and nb == 0:
            by[c.split("#", 1)[0]].append((c, m))
    S = [(a, c, ws, by.get(c, [])) for a, c, ws in batch.seeds(dst)]
    if only:
        S = S[:only]
    t = time.time()
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        out = [r for rs in ex.map(one, S) for r in rs]
    reused = sum(1 for _, c, _, s in S if s)
    st = collections.Counter(
        "error" if b < 0 else ("ok" if b == 0 else "bad") for _, _, b, _, _ in out
    )
    print(
        f"sm_{src} -> sm_{dst}: {len(S)} classes ({reused} with a source model) "
        f"in {time.time()-t:.0f}s: {dict(st)}",
        flush=True,
    )
    if not only:
        pickle.dump(out, open(config.WORK / f"models_sm{dst}.pkl", "wb"))


if __name__ == "__main__":
    main(
        int(sys.argv[1]),
        int(sys.argv[2]),
        sys.argv[3] if len(sys.argv) > 3 else None,
        int(sys.argv[4]) if len(sys.argv) > 4 else 0,
    )
