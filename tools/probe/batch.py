"""Probe every class of an arch; summarise how many models verify."""

import collections
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, ".")
import model  # noqa: E402
import nv  # noqa: E402


def fit(arch, cls, w):
    """Probe one seed word into a verified (as far as possible) model."""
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
    if bad:
        # retry from a generic seed (no special numbers, no RZ)
        w2 = model.dense_seed(m)
        if w2 is not None and nv.decode(arch, [w2])[0][0] == "ok":
            m2 = model.probe(arch, w2, m.width, m.guard_bits)
            bad2 = model.exactness_failures(model.verify(m2, 96))
            if bad2:
                model.refine(m2)
                model.repair(m2)
                bad2 = model.exactness_failures(model.verify(m2, 96))
            if len(bad2) < len(bad):
                m, bad = m2, bad2
    # special numeric values that alias (IMAD.SHL, IMAD.MOV ...)
    if model.numeric_aliases(m):
        bad = model.exactness_failures(model.verify(m, 96))
    return (cls, m, len(bad), bad[:2], None)


def one(args):
    """Best model for a class, plus extra forms for the class's seed words
    that model cannot decode at all (a multi-bit field whose single-bit flips
    are all refused looks fixed from one seed)."""
    arch, cls, ws = args
    best = None
    err = None
    for w in ws[:3]:
        try:
            r = fit(arch, cls, w)
            if best is None or r[2] < best[2]:
                best = r
            if not r[2]:
                break
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    if best is None:
        return [(cls, None, -1, [], err)]
    return extend(arch, cls, ws, [best])


def fixed_mismatch(m, w) -> bool:
    """w differs from every form of m's tree in a bit the form holds fixed."""
    o = m.route(w)
    return any(((w >> b) & 1) != v for b, v in o.fixed.items())


def extend(arch, cls, ws, out, limit=4):
    """Probe extra forms for seed words no model accepts because they differ
    in bits the models hold fixed (a group refused at the seed is repair's
    business, not a new form)."""
    for w in ws:
        if len(out) > limit:
            break
        if any(r[1].predict(w) is not None for r in out):
            continue
        if not all(fixed_mismatch(r[1], w) for r in out):
            continue
        try:
            out.append(fit(arch, f"{cls}#{len(out)}", w))
        except Exception:  # noqa: S112 - a seed that will not probe adds no form
            continue
    return out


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

    by = collections.defaultdict(list)
    for x in recs:
        if x.get("compute", True):
            w = x["lo"] | (x["hi"] << 64)
            w = model.normalise_seed(w, arch)
            by[x["cls"]].append(w)
    out = []
    allw = [w for ws in by.values() for w in ws]
    res = dict(zip(allw, nv.decode(arch, allw)))
    for c, ws in by.items():
        ok = [w for w in ws if res[w][0] == "ok" and "INVALID" not in res[w][1]]
        ok.sort(key=lambda w: genericness(model.strip_guard(res[w][1])))
        if ok:
            out.append((arch, c, ok))
    return out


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
        R = [r for rs in ex.map(one, S) for r in rs]
    st = collections.Counter(
        "error" if b < 0 else ("ok" if b == 0 else "bad") for _, _, b, _, _ in R
    )
    print(f"sm_{arch}: {len(R)} classes probed in {time.time()-t:.0f}s: {dict(st)}")
    pickle.dump(R, open(__import__("config").WORK / f"models_sm{arch}.pkl", "wb"))
