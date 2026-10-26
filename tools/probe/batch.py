"""Probe every class of an arch; summarise how many models verify."""

import collections
import json
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, ".")
import model  # noqa: E402


def one(args):
    arch, cls, ws = args
    best = None
    err = None
    for w in ws[:3]:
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
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    return best or (cls, None, -1, [], err)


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
        R = list(ex.map(one, S))
    st = collections.Counter(
        "error" if b < 0 else ("ok" if b == 0 else "bad") for _, _, b, _, _ in R
    )
    print(f"sm_{arch}: {len(R)} classes probed in {time.time()-t:.0f}s: {dict(st)}")
    pickle.dump(R, open(__import__("config").WORK / f"models_sm{arch}.pkl", "wb"))
