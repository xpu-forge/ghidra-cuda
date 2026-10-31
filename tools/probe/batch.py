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
            if bad:
                # a number printed signed for some field values only: from a
                # seed whose number is negative those fields become mode bits
                w3 = model.dense_seed(m, top=True)
                if w3 is not None and nv.decode(arch, [w3])[0][0] == "ok":
                    m3 = model.probe(arch, w3, m.width, m.guard_bits)
                    bad3 = model.exactness_failures(model.verify(m3, 96))
                    if bad3:
                        model.refine(m3)
                        model.repair(m3)
                        bad3 = model.exactness_failures(model.verify(m3, 96))
                    if len(bad3) < len(bad):
                        m, bad = m3, bad3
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
            and not model.reserved(res[w][1])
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
    """Lower is better: seeds whose operands avoid special values, then the
    fullest rendering (an elided offset or register hides its field)."""
    return (
        t.count("RZ") + t.count("URZ") + t.count("PT") + t.count("0x0") + t.count("!"),
        -len(model.atoms(t)),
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
        ok = [w for w in ws if res[w][0] == "ok" and not model.reserved(res[w][1])]
        ok.sort(key=lambda w: genericness(model.strip_guard(res[w][1])))
        if ok:
            out.append((arch, c, ok))
    return out


def covered(r, ws, res):
    """Seed words a probe result (model plus alternates) renders exactly;
    a model that does not verify counts one less, to break ties."""
    m = r[1]
    if m is None:
        return -1
    ms = [m] + list(getattr(m, "alternates", []) or [])
    n = 0
    for w in ws:
        k, t = res[w]
        if k == "ok" and any(
            model.canon(x.predict(w) or "") == model.canon(t) for x in ms
        ):
            n += 1
    return n - (0.5 if r[2] != 0 else 0)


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
    only = next((a[7:] for a in argv if a.startswith("--only=")), None)
    if only:
        # re-probe the listed classes (one per line), keeping per class the
        # model that renders more of its seed words exactly
        want = set(open(only).read().split())
        old = {r[0]: r for r in pickle.load(open(out, "rb"))}
        S = [s for s in S if s[1] in want]
        # probe first from the seed words the kept model does not render: a
        # field seen only there (a signed number, a mode bit) then shapes it
        allw = [w for _, _, ws in S for w in ws]
        res0 = dict(zip(allw, nv.decode(arch, allw)))

        def missed(c, w):
            r = old.get(c)
            k, t = res0[w]
            if r is None or r[1] is None or k != "ok":
                return False
            ms = [r[1]] + list(getattr(r[1], "alternates", []) or [])
            return not any(
                model.canon(x.predict(w) or "") == model.canon(t) for x in ms
            )

        S = [(a, c, sorted(ws, key=lambda w: not missed(c, w))) for a, c, ws in S]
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
    if only:
        seeds_of = {c: ws for _, c, ws in S}
        res = {}
        allw = [w for ws in seeds_of.values() for w in ws]
        res = dict(zip(allw, nv.decode(arch, allw)))
        took = 0
        for r in R:
            o = old.get(r[0])
            ws = seeds_of[r[0]]
            if o is None or covered(r, ws, res) > covered(o, ws, res):
                old[r[0]] = r
                took += 1
        print(f"sm_{arch}: {took} of {len(R)} re-probed classes improved")
        R = list(old.values())
        pickle.dump(R, open(out, "wb"))
        return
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
