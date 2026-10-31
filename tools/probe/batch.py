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
            if best is None or len(bad) < best[2]:
                best = (cls, m, len(bad), bad[:2], None)
            if not bad:
                break
        except Exception as e:
            err = f"{type(e).__name__}: {e}"
    if best is not None:
        model.pin_special_numbers(best[1])
        model.add_hidden_reuse(best[1])
        best[1].alternates = alternates(arch, ws, best[1])
        for a in best[1].alternates:
            model.pin_special_numbers(a)
            model.add_hidden_reuse(a)
    return best or (cls, None, -1, [], err)


def alternates(arch, ws, m, limit=None, others=()):
    """Further root forms for the class's seed words the model declines
    (a dimension bit refused at the seed but valid with another value, say).
    Each is probed from the first uncovered word and kept when it renders no
    word wrongly.  Words one of `others` (the class's other forms) takes
    need no new form."""
    if limit is None:
        limit = int(__import__("os").environ.get("PROBE_ALT_LIMIT", "6"))
    models, out, tried = [m, *others], [], set()
    res = dict(zip(ws, nv.decode(arch, ws)))
    for _ in range(limit):
        unc = [
            w
            for w in ws
            if w not in tried
            and res[w][0] == "ok"
            and "INVALID" not in res[w][1]
            and all(x.predict(w) is None for x in models)
        ]
        if not unc:
            break
        w2 = unc[0]
        tried.add(w2)
        try:
            m2 = model.probe(arch, w2, m.width, m.guard_bits)
            bad = model.exactness_failures(model.verify(m2, 96))
            if bad:
                model.refine(m2)
                model.repair(m2)
                bad = model.exactness_failures(model.verify(m2, 96))
        except Exception:
            continue
        if model.wrong_renderings(bad) and model.prune_wrong(m2):
            continue
        models.append(m2)
        out.append(m2)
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
    import nv

    by = collections.defaultdict(list)
    for x in recs:
        if __import__("config").wanted(x):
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


def alts_job(args):
    arch, cls, ws, m = args
    try:
        return cls, alternates(arch, ws, m)
    except Exception:
        return cls, []


def main(argv):
    # batch.py <arch> [limit]       probe every class
    # batch.py <arch> --redo-bad    re-probe only the classes whose model did
    #                               not verify, keeping the better model
    # batch.py <arch> --alts        add alternate root forms to every model
    arch = int(argv[1])
    redo = "--redo-bad" in argv
    alts = "--alts" in argv
    args = [a for a in argv[2:] if not a.startswith("--")]
    lim = int(args[0]) if args else 0
    out = __import__("config").WORK / f"models_sm{arch}.pkl"
    S = seeds(arch)
    old = {}
    if redo or alts:
        # our own batch.py output
        old = {r[0]: r for r in pickle.load(open(out, "rb"))}
    if redo:
        S = [s for s in S if s[1] not in old or old[s[1]][2] != 0]
    if lim:
        S = S[:lim]
    t = time.time()
    procs = int(__import__("os").environ.get("BATCH_PROCS", "6"))
    if alts:
        jobs = [(a, c, ws, old[c][1]) for a, c, ws in S if c in old and old[c][1]]
        with ProcessPoolExecutor(max_workers=procs) as ex:
            got = dict(ex.map(alts_job, jobs))
        for c, al in got.items():
            old[c][1].alternates = al
        R = list(old.values())
        n = sum(len(al) for al in got.values())
        print(
            f"sm_{arch}: {n} alternate forms for {sum(1 for a in got.values() if a)} classes"
        )
        pickle.dump(R, open(out, "wb"))
        return
    with ProcessPoolExecutor(max_workers=procs) as ex:
        R = list(ex.map(one, S))
    if redo:
        for r in R:
            o = old.get(r[0])
            if o is None or o[2] < 0 or (r[2] >= 0 and r[2] < o[2]):
                old[r[0]] = r
        R = list(old.values())
    st = collections.Counter(
        "error" if b < 0 else ("ok" if b == 0 else "bad") for _, _, b, _, _ in R
    )
    print(f"sm_{arch}: {len(R)} classes probed in {time.time()-t:.0f}s: {dict(st)}")
    pickle.dump(R, open(out, "wb"))


if __name__ == "__main__":
    main(sys.argv)
