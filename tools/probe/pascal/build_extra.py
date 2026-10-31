"""Generated layer for an arch that extends another one's language.

  python3 build_extra.py 61 60

Emits only the forms of the first arch whose seed words nvdisasm for the base
arch refuses (sm_61 adds IDP to sm_60), with their own symbol prefix, into
sass_gen_sm<arch>.sinc.  The language is the base arch's merged language
plus this layer: sass_merged_sm<arch>.slaspec.  Run build_merged.py (or, for
an arch with no hand-written grammar, build_arch.py) for the base arch first.
"""

from __future__ import annotations

import collections
import json
import pickle
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_arch as BA  # noqa: E402
import emit  # noqa: E402
import gcheck  # noqa: E402
import model  # noqa: E402

L = BA.L


def base_refuses(arch: int, base: int) -> set[str]:
    """Classes of `arch` every seed word of which nvdisasm for `base` refuses."""
    import batch
    import nv

    out = set()
    for _a, cls, ws in batch.seeds(arch):
        res = nv.decode(base, ws)
        if all(k != "ok" or "INVALID" in t for k, t in res):
            out.add(cls)
    return out


def main(arch: int, base: int) -> None:
    BA.SRC[arch] = BA.config.WORK / f"models_sm{arch}.pkl"
    R = pickle.load(
        open(BA.config.WORK / f"models_sm{arch}.pkl", "rb")
    )  # batch.py output
    extra = base_refuses(arch, base)
    print(f"sm_{arch}: {len(extra)} classes sm_{base} refuses: {sorted(extra)}")
    E = emit.Emitter(prefix="q")
    E.ctrl_slot = arch < 70
    for cls, m in BA.prepare(arch, R):
        if cls in extra:
            E.model_tree(m, cls)
    # the base arch's merged language, or its generated-only one when it has
    # no hand-written grammar (Maxwell)
    merged = L / f"sass_merged_sm{base}.slaspec"
    base_spec = (
        merged if merged.exists() else L / f"sass_gen_sm{base}.slaspec"
    ).read_text()
    spec = L / f"sass_merged_sm{arch}.slaspec"
    fields = "sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc"
    base_fields = (L / f"sass_gen_sm{base}_fields.sinc").read_text()

    import re

    have = set(
        re.findall(
            r"define pcodeop (\w+);", (L / f"sass_gen_sm{base}.sinc").read_text()
        )
    )

    def write() -> str:
        E.pcodeops -= have  # defined by the base layer
        E.write(str(L / f"sass_gen_sm{arch}"))
        (L / fields).write_text(
            base_fields + (L / f"sass_gen_sm{arch}_fields.sinc").read_text()
        )
        spec.write_text(base_spec + f'@include "sass_gen_sm{arch}.sinc"\n')
        p = subprocess.run(
            [str(BA.G / "support" / "sleigh"), spec.name],
            cwd=L,
            capture_output=True,
            text=True,
        )
        return "\n".join(
            ln for ln in (p.stdout + p.stderr).splitlines() if "ERROR" in ln
        )

    errs = write()
    BA.resolve_conflicts(E, arch, spec.name, write)
    errs = write()
    if errs:
        print(errs[:3000])
        return
    lid = f"SASS:LE:64:merged_sm{arch}"
    s = (L / "sass.ldefs").read_text()
    if lid not in s:
        s = s.replace(
            "</language_definitions>",
            f"""  <language processor="NVIDIA SASS" endian="little" size="64" variant="merged_sm{arch}" version="1.0"
           slafile="sass_merged_sm{arch}.sla" processorspec="{'sass.pspec' if arch >= 70 else 'sass_pascal.pspec'}" id="{lid}">
    <description>merged sm_{arch}</description>
    <compiler name="nvcc" spec="sass.cspec" id="nvcc"/>
  </language>
</language_definitions>""",
        )
        (L / "sass.ldefs").write_text(s)
    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    words = [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in recs
        if r.get("compute", True)
    ]
    rows = gcheck.check(lid, arch, words)
    c = collections.Counter(r[3] for r in rows)
    print(f"sm_{arch} merged: {dict(c)}  exact {100*c['exact']/max(1, len(rows)):.2f}%")
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(BA.config.WORK / f"check_merged_sm{arch}.json", "w"),
    )


if __name__ == "__main__":
    import os

    if os.environ.get("PYTHONHASHSEED") != "0":
        # fixed string hashing, so two builds from the same inputs agree
        os.environ["PYTHONHASHSEED"] = "0"
        os.environ.setdefault("PYTHONUNBUFFERED", "1")  # the logs stay live
        os.execv(sys.executable, [sys.executable] + sys.argv)
    main(int(sys.argv[1]), int(sys.argv[2]))
