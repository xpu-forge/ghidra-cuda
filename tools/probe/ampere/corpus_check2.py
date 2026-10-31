"""Exactness of a language on real compiler-emitted words (any arch)."""

import collections
import json
import sys

sys.path.insert(0, ".")
import build_arch as BA  # noqa: E402
import gcheck  # noqa: E402
import model  # noqa: E402

arch = int(sys.argv[1])
lang = sys.argv[2]
words = BA.corpus_words(arch)
rows = gcheck.check(lang, arch, words)
c = collections.Counter(r[3] for r in rows)
good = sum(v for k, v in c.items() if k.startswith("exact"))
print(
    f"{lang}: {len(words)} corpus words: {dict(c)}  text-correct {100 * good / max(1, len(rows)):.2f}%"
)
bad = collections.Counter(
    model.base_mnem(model.strip_guard(r[1]))
    for r in rows
    if not r[3].startswith("exact")
)
print("  not correct, by mnemonic:", bad.most_common(20))
json.dump(
    [(hex(w), t, g, v) for w, t, g, v in rows if not v.startswith("exact")],
    open(__import__("config").WORK / f'corpus_bad_{lang.split(":")[-1]}.json', "w"),
)
