"""Why classes are excluded after the full preparation pipeline."""

import collections
import pickle
import sys

sys.path.insert(0, ".")
import emit  # noqa: E402
import model  # noqa: E402

arch = int(sys.argv[1])
pkl = sys.argv[2] if len(sys.argv) > 2 else f"models_sm{arch}.pkl"
R = pickle.load(open(pkl, "rb"))  # local file written by batch.py
cat = collections.Counter()
ex = collections.defaultdict(list)
for c, m, b, bb, e in R:
    if m is None:
        cat["error"] += 1
        ex["error"].append((c, e))
        continue
    if b != 0:
        model.refit(m)
        model.dedupe_tokens(m)
        b = len(model.exactness_failures(model.verify(m, 96)))
    if b != 0:
        model.repair(m)
    model.numeric_aliases(m)
    model.post(m)
    if not emit.Emitter.emittable(m):
        wide = [
            g for g in m.groups if g.numeric is None and len(g.bits) > model.ENUM_LIMIT
        ]
        cat["wide"] += 1
        ex["wide"].append(
            (
                c,
                m.text,
                [
                    (
                        len(g.bits),
                        g.segments,
                        getattr(g, "unfit", None) and list(g.unfit.items())[:2],
                    )
                    for g in wide
                ][:1],
            )
        )
        continue
    bad = model.exactness_failures(model.verify(m, 128))
    if bad:
        k = "none" if bad[0][2] is None else "mismatch"
        cat["fail_" + k] += 1
        ex["fail_" + k].append((c, bad[0][1], bad[0][2]))
print(cat)
for k, v in ex.items():
    print("==", k)
    for x in v[:12]:
        print("  ", str(x)[:230])
