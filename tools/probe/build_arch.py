"""Emit a standalone generated-only language for one arch and score it.

python3 build_arch.py 80      (needs models_sm80.pkl from batch.py)
"""

from __future__ import annotations

import collections
import json
import pickle
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import config  # noqa: E402
import emit  # noqa: E402
import gcheck  # noqa: E402
import model  # noqa: E402

ROOT = Path(__file__).resolve().parent
G = config.GHIDRA
L = G / "Ghidra" / "Extensions" / "ghidra-cuda" / "data" / "languages"


def register_language(arch: int) -> str:
    lid = f"SASS:LE:64:gen_sm{arch}"
    pspec = "sass.pspec" if arch >= 70 else "sass_pascal.pspec"
    s = (L / "sass.ldefs").read_text()
    if lid not in s:
        entry = f"""  <language processor="NVIDIA SASS"
           endian="little"
           size="64"
           variant="gen_sm{arch}"
           version="1.0"
           slafile="sass_gen_sm{arch}.sla"
           processorspec="{pspec}"
           id="{lid}">
    <description>probe-generated sm_{arch}</description>
    <compiler name="nvcc" spec="sass.cspec" id="nvcc"/>
  </language>
"""
        s = s.replace("</language_definitions>", entry + "</language_definitions>")
        (L / "sass.ldefs").write_text(s)
    return lid


HW_FILES = {
    90: [
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_volta.sinc",
        "sass_turing.sinc",
        "sass_hopper.sinc",
        "sass_misc.sinc",
    ],
    60: [
        "sass_pascal_int.sinc",
        "sass_pascal_float.sinc",
        "sass_pascal_memory.sinc",
        "sass_pascal_control.sinc",
    ],
    80: [
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_misc.sinc",
    ],
}


def corpus_words(arch: int) -> list[int]:
    import glob
    import subprocess

    import nv

    fam = {
        80: ["sm80", "sm_86", "sm_89"],
        90: ["sm_90"],
        75: ["sm_75"],
        70: ["sm_70", "sm_72"],
        60: ["sm_60", "sm_61"],
    }.get(arch, [f"sm_{arch}"])
    words = set()
    for f in glob.glob(str(config.CORPUS / "*.cubin")):
        if not any(x in f for x in fam):
            continue
        out = subprocess.run(
            [nv.NVDISASM, "-hex", f], capture_output=True, text=True
        ).stdout.splitlines()
        for i, ln in enumerate(out):
            m = re.search(
                r"/\*[0-9a-f]{4,}\*/\s*(.*?)\s*;\s*/\* (0x[0-9a-f]{16}) \*/", ln
            )
            if m and arch < 70:
                words.add(int(m.group(2), 16))
            elif m and i + 1 < len(out):
                m2 = re.search(r"/\* (0x[0-9a-f]{16}) \*/", out[i + 1])
                if m2:
                    words.add((int(m2.group(1), 16) << 64) | int(m.group(2), 16))
    return sorted(words)


def corpus_owners(
    arch: int, lang: str, gen_sinc: Path, words: list[int]
) -> dict[int, str]:
    """corpus word -> generated constructor tag that decodes it."""
    import ctors as CT

    text = gen_sinc.read_text().splitlines()
    tag_at = {}
    for i, ln in enumerate(text, 1):
        mm = re.match(r"^# (\S+): ", ln)
        if mm:
            tag_at[i + 1] = mm.group(1)
    out = {}
    for w, (txt, locs) in zip(words, CT.ctors(lang, arch, words)):
        if locs and locs[0].startswith(gen_sinc.name + ":"):
            ln = int(locs[0].split(":")[1])
            if ln in tag_at:
                out[w] = tag_at[ln]
    return out


def choose_semantics(
    arch: int, E: emit.Emitter, extra_samples: dict | None = None
) -> dict:
    """tag -> (body, extra pattern symbols) from the hand-written grammar."""
    import collections

    import ctors as CT
    import nv
    import transplant as TP

    files = HW_FILES.get(arch)
    if not files:
        return {}
    lib = TP.Library(L, files)
    tags = [t for t in E.tags if E.samples.get(t)]
    words, owner = [], []
    for t in tags:
        for w in E.samples[t]:
            words.append(w)
            owner.append(t)
    for w, t in (extra_samples or {}).items():
        words.append(w)
        owner.append(t)
    hw = CT.ctors(f"SASS:LE:64:sm_{arch}", arch, words)
    ref = nv.decode_raw(arch, words)
    votes = collections.defaultdict(collections.Counter)
    for t, (htxt, locs), (k, nt) in zip(owner, hw, ref):
        if k != "ok" or not locs:
            continue
        if gcheck.norm(htxt) == gcheck.norm(nt):
            votes[t][locs[0]] += 1
    out = {}
    stats = collections.Counter()
    for t in tags:
        if not votes[t]:
            stats["no exact hand-written decode"] += 1
            continue
        ((loc, n),) = votes[t].most_common(1)
        if len(votes[t]) > 1:
            stats["several hand-written constructors (majority used)"] += 1
        r = lib.rebind(loc, E.optabs_of.get(t, []))
        if r is None:
            stats["operand layout differs"] += 1
            continue
        out[t] = r
        stats["transplanted"] += 1
    print("semantics:", dict(stats))
    return out


_PREPARED: dict = {}


def prepare(arch: int, R):
    """Repair / post-process / verify once; returns the emittable models."""
    key = (arch, id(R))
    if key in _PREPARED:
        return _PREPARED[key]
    keep = []
    for cls, m, nbad, _bad, err in R:
        if m is None:
            continue
        if nbad != 0:
            model.refit(m)
            model.dedupe_tokens(m)
            nbad = len(model.exactness_failures(model.verify(m, 96)))
        if nbad != 0:
            model.interact_merge(m)
            nbad = len(model.exactness_failures(model.verify(m, 96)))
        if nbad != 0 and model.repair(m) != 0:
            continue
        model.numeric_aliases(m)
        model.post(m)
        if not emit.Emitter.emittable(m):
            continue
        if nbad != 0 and model.exactness_failures(model.verify(m, 128)):
            continue
        keep.append((cls, m))
    print(f"{len(keep)} of {len(R)} class models kept")
    _PREPARED[key] = keep
    return keep


def emit_arch(arch: int, R, overrides=None) -> emit.Emitter:
    E = emit.Emitter(prefix="p")
    if overrides:
        E.sem_override = overrides
    for cls, m in prepare(arch, R):
        E.model_tree(m, cls)
    return E


def compile_lang(arch: int) -> str:
    base = "sass_base.sinc" if arch >= 70 else "sass_pascal_base.sinc"
    (L / f"sass_gen_sm{arch}.slaspec").write_text(
        f'@include "{base}"\n@include "sass_gen_sm{arch}.sinc"\n'
    )
    p = subprocess.run(
        [str(G / "support" / "sleigh"), f"sass_gen_sm{arch}.slaspec"],
        cwd=L,
        capture_output=True,
        text=True,
    )
    return "\n".join(
        ln
        for ln in (p.stdout + p.stderr).splitlines()
        if re.search(r"^Error|ERROR|onflict", ln)
    )


def main(arch: int):
    # models_sm*.pkl are written by batch.py in this directory; never loaded from elsewhere
    R = pickle.load(
        open(
            config.WORK
            / (
                f"models_sm{arch}.pkl"
                if len(sys.argv) < 3 or sys.argv[2].startswith("--")
                else sys.argv[2]
            ),
            "rb",
        )
    )
    E = emit_arch(arch, R)
    if "--transplant" in sys.argv:
        ov = choose_semantics(arch, E)
        R = pickle.load(
            open(
                config.WORK
                / (
                    f"models_sm{arch}.pkl"
                    if len(sys.argv) < 3 or sys.argv[2].startswith("--")
                    else sys.argv[2]
                ),
                "rb",
            )
        )
        E = emit_arch(arch, R, ov)
        E.write(str(L / f"sass_gen_sm{arch}"))
        fields_inc = "sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc"
        (L / fields_inc).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())
        for _ in range(6):
            errs = compile_lang(arch)
            bad_lines = sorted(
                {int(x) for x in re.findall(r"sass_gen_sm\d+\.sinc:(\d+)", errs)}
            )
            if not bad_lines:
                break
            text = (L / f"sass_gen_sm{arch}.sinc").read_text().splitlines()
            drop = set()
            for ln in bad_lines:
                for k in range(ln - 1, max(ln - 4, 0), -1):
                    mm = (
                        re.match(r"^# (\S+): ", text[k - 1])
                        if k - 1 < len(text)
                        else None
                    )
                    if mm:
                        drop.add(mm.group(1))
                        break
            if not drop:
                print(errs[:2000])
                break
            print(f"dropping {len(drop)} transplanted bodies that do not compile")
            for t in drop:
                ov.pop(t, None)
            R = pickle.load(
                open(
                    config.WORK
                    / (
                        f"models_sm{arch}.pkl"
                        if len(sys.argv) < 3 or sys.argv[2].startswith("--")
                        else sys.argv[2]
                    ),
                    "rb",
                )
            )
            E = emit_arch(arch, R, ov)
            E.write(str(L / f"sass_gen_sm{arch}"))
    E.write(str(L / f"sass_gen_sm{arch}"))
    # the field include inside instr128 is shared; point it at this arch's fields
    fields_inc = "sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc"
    (L / fields_inc).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())
    errs = compile_lang(arch)
    print(
        f"emitted {len(E.ctors)} constructors, {len(E.tables)} tables, {len(E.fields)} fields;"
        f" {len(getattr(E, 'dup_conflicts', []))} same-pattern/different-display pairs dropped"
    )
    if errs:
        print(errs[:3000])
        return
    lid = register_language(arch)
    recs = [json.loads(ln) for ln in open(config.SEEDS / f"sm_{arch}.jsonl")]
    words = [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in recs
        if r.get("compute", True)
    ]
    rows = gcheck.check(lid, arch, words)
    c = collections.Counter(r[3] for r in rows)
    print(
        f"sm_{arch} generated-only: {dict(c)}  exact {100*c['exact']/max(1,len(rows)):.2f}%"
    )
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(config.WORK / f"check_sm{arch}.json", "w"),
    )


if __name__ == "__main__":
    main(int(sys.argv[1]))
