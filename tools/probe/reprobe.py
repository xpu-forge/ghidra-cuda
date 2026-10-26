"""Probe again only some classes of an arch and update its models pickle.

python3 reprobe.py 60 [--all] [--failing] [--missing] [--keep-better] [CLASS ...]

--failing re-probes every class whose stored model did not verify (or
errored); --missing probes the seed classes the pickle has no entry for;
--keep-better keeps a stored model that verifies better than the new one.  The pickle is rewritten in place; the old one is kept as .bak.
"""

import os
import pickle
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import batch  # noqa: E402
import config  # noqa: E402

if __name__ == "__main__":
    arch = int(sys.argv[1])
    want = {a for a in sys.argv[2:] if not a.startswith("--")}
    pkl = config.WORK / f"models_sm{arch}.pkl"
    R = pickle.load(open(pkl, "rb"))  # written by batch.py
    if "--failing" in sys.argv:
        want |= {c for c, _m, b, _bad, _e in R if b != 0}
    allseeds = batch.seeds(arch)
    if "--all" in sys.argv:
        want |= {s[1] for s in allseeds}
    if "--missing" in sys.argv:
        have = {x[0] for x in R}
        want |= {s[1] for s in allseeds if s[1] not in have}
    S = [s for s in allseeds if s[1] in want]
    t = time.time()
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        new = {r[0]: r for r in ex.map(batch.one, S)}
    for c, r in list(new.items()):
        old = next((x for x in R if x[0] == c), None)
        print(f"{c}: {old[2] if old else 'new'} -> {r[2]}  {r[4] or ''}")
        worse = (
            old is not None
            and old[1] is not None
            and 0 <= old[2] < (r[2] if r[2] >= 0 else 1 << 30)
        )
        if "--keep-better" in sys.argv and worse:
            print(f"  {c}: keeping the old model")
            del new[c]
    shutil.copy(pkl, str(pkl) + ".bak")
    R = [new.get(x[0], x) for x in R] + [
        r for c, r in new.items() if c not in {x[0] for x in R}
    ]
    pickle.dump(R, open(pkl, "wb"))
    print(f"{len(new)} classes re-probed in {time.time() - t:.0f}s")
