"""Probe every class of an arch; summarise how many models verify."""

import collections
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, ".")
import model  # noqa: E402


def wide_reseeds(m, n=3):
    """Seeds with the bits of each unfittable wide group randomised.

    A wide group usually means two fields sharing one operand because the
    seed holds a special value (an address register of RZ makes the
    register and the offset print as one atom).  From a random value of the
    group the fields print apart and the special value becomes an alias."""
    import random

    rng = random.Random(m.seed)
    out = []
    for g in m.groups:
        if g.numeric is not None or len(g.bits) <= model.ENUM_LIMIT:
            continue
        for _ in range(n):
            w = m.seed
            for b in g.bits:
                w = (w & ~(1 << b)) | (rng.getrandbits(1) << b)
            out.append(w)
    return out


def one(args):
    arch, cls, ws = args
    best = None
    err = None
    queue = list(ws[:3])
    tried = 0
    while queue and tried < 6:
        w = queue.pop(0)
        tried += 1
        try:
            m = model.probe(
                arch,
                w,
                128 if arch >= 70 else 64,
                [12, 13, 14, 15] if arch >= 70 else [16, 17, 18, 19],
            )
            bad = model.exactness_failures(model.verify(m, 96))
            if bad:
                model.refine(m)
                model.repair(m)
                bad = model.exactness_failures(model.verify(m, 96))
            if best is None or len(bad) < best[2]:
                best = (cls, m, len(bad), bad[:2], None)
            if not bad:
                break
            if w in ws:
                queue[:0] = wide_reseeds(m)
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    if best is not None and best[1] is not None:
        add_alternates(arch, best[1])
    return best or (cls, None, -1, [], err)


def add_alternates(arch, m, limit=3):
    """Probe the alternate roots a form points at (the same instruction with
    an operand nvdisasm omits at its default) and keep those that verify."""
    m.alts = []
    for w in getattr(m, "alt_seeds", [])[:limit]:
        try:
            a = model.probe(
                arch,
                w,
                128 if arch >= 70 else 64,
                [12, 13, 14, 15] if arch >= 70 else [16, 17, 18, 19],
            )
            bad = model.exactness_failures(model.verify(a, 96))
            if bad:
                model.refine(a)
                model.repair(a)
                bad = model.exactness_failures(model.verify(a, 96))
            if not bad:
                m.alts.append(a)
        except Exception:  # nosec - a refused alternate seed is just skipped
            pass


def genericness(t):
    """Lower is better: seeds whose operands avoid special values."""
    return (
        t.count("RZ") + t.count("URZ") + t.count("PT") + t.count("0x0") + t.count("!"),
        len(t),
    )


def seeds(arch):
    recs = [
        json.loads(ln) for ln in open(__import__("config").SEEDS / f"sm_{arch}.jsonl")
    ]
    import nv

    by = collections.defaultdict(list)
    mnem = {}
    for x in recs:
        if x.get("compute", True):
            w = x["lo"] | (x["hi"] << 64)
            w = model.normalise_seed(w, arch)
            by[x["cls"]].append(w)
            mnem[x["cls"]] = x.get("mnemonic", "")
    out = []
    allw = [w for ws in by.values() for w in ws]
    res = dict(zip(allw, nv.decode(arch, allw)))
    for c, ws in by.items():
        ok = [w for w in ws if res[w][0] == "ok" and "INVALID" not in res[w][1]]
        if not ok and any(ws):
            ok, more = near_seeds(arch, ws, mnem[c])
            res.update(more)
        ok.sort(key=lambda w: genericness(model.strip_guard(res[w][1])))
        if ok:
            out.append((arch, c, ok))
    return out


def near_seeds(arch, ws, mnem, n=4):
    """Accepted words one or two bit flips from refused seed words, with the
    class's base mnemonic.  A seed is only a starting point: some encoded
    defaults are values nvdisasm refuses (F2I, TXQ, SYNC)."""
    import itertools

    import nv

    width = 128 if arch >= 70 else 64
    top = width - 16  # leave the opcode bits alone
    out, seen = [], {}
    for w in ws[:2]:
        cands = [w ^ (1 << b) for b in range(top)]
        cands += [
            w ^ (1 << a) ^ (1 << b)
            for a, b in itertools.combinations(range(0, top, 1), 2)
        ][:4096]
        for c, r in zip(cands, nv.decode(arch, cands)):
            seen[c] = r
            k, t = r
            if k == "ok" and "INVALID" not in t:
                if (
                    model.base_mnem(model.strip_guard(t)).split(".")[0]
                    == mnem.split(".")[0]
                ):
                    out.append(c)
                    if len(out) >= n:
                        return out, seen
    return out, seen


if __name__ == "__main__":
    arch = int(sys.argv[1])
    lim = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    S = seeds(arch)
    if lim:
        S = S[:lim]
    t = time.time()
    with ProcessPoolExecutor(
        max_workers=int(__import__("os").environ.get("BATCH_PROCS", "6"))
    ) as ex:
        R = list(ex.map(one, S))
    st = collections.Counter(
        "error" if b < 0 else ("ok" if b == 0 else "bad") for _, _, b, _, _ in R
    )
    print(f"sm_{arch}: {len(R)} classes probed in {time.time()-t:.0f}s: {dict(st)}")
    pickle.dump(R, open(__import__("config").WORK / f"models_sm{arch}.pkl", "wb"))
