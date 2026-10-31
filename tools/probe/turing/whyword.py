"""Which probed forms nearly match a word, and which fixed bits disagree."""

import pickle
import sys

sys.path.insert(0, ".")

arch = int(sys.argv[1])
pkl = sys.argv[2]
words = [int(w, 16) for w in sys.argv[3:]]
R = pickle.load(open(pkl, "rb"))  # local file written by batch.py
forms = []


def walk(m, tag):
    forms.append((tag, m))
    for i, c in enumerate(m.children):
        walk(c, f"{tag}.{i}")


for c, m, b, _, e in R:
    if m is not None:
        walk(m, c)
for w in words:
    best = []
    for tag, m in forms:
        mis = [bt for bt, v in m.fixed.items() if ((w >> bt) & 1) != v]
        best.append((len(mis), tag, m.text, sorted(mis)))
    best.sort()
    print(hex(w))
    for x in best[:4]:
        print("   ", x[0], x[1], "|", x[2], "| mismatched fixed bits", x[3][:12])
