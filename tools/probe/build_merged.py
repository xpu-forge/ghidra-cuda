"""Merged language: hand-written sub-tables + hand-written root constructors
for opcodes no generated form covers + generated constructors (with
hand-written semantics transplanted where available).

  python3 build_merged.py 80 [models.pkl] [--transplant]
"""

from __future__ import annotations

import collections
import json
import pickle
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_arch as BA  # noqa: E402
import emit  # noqa: E402
import gcheck  # noqa: E402
import model  # noqa: E402

L = BA.L
G = BA.G
HW = {
    80: (
        "sass_base.sinc",
        [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_misc.sinc",
        ],
        [],
    ),
    60: (
        "sass_pascal_base.sinc",
        [
            "sass_pascal_int.sinc",
            "sass_pascal_float.sinc",
            "sass_pascal_memory.sinc",
            "sass_pascal_control.sinc",
        ],
        [],
    ),
}


def form_ops(E: emit.Emitter, arch: int = 80) -> set[int]:
    ops = set()
    for t, ws in E.samples.items():
        for w in ws:
            ops.add(w & 0xFFF if arch >= 70 else (w >> 48) & 0xFFFF)
    return ops


drop_locs_observed: list = []
GEN_EXACT: dict = {}
WORDS: list = []


def intercepts(arch: int, lid: str) -> set[str]:
    """Hand-written roots that, in the merged language, take words the
    generated layer renders exactly, and are not the only right rendering of
    any observed word."""
    import ctors as CT
    import nv

    words = WORDS
    got = CT.ctors(lid, arch, words)
    ref = nv.decode_raw(arch, words)
    stolen, right = collections.Counter(), collections.Counter()
    for w, (txt, locs), (k, t) in zip(words, got, ref):
        if not locs or k != "ok" or not locs[0].startswith(f"m{arch}_"):
            continue
        loc = locs[0][len(f"m{arch}_") :]
        ok = gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt)
        if ok and not GEN_EXACT.get(w):
            right[loc] += 1  # only this root renders it right
        elif not ok and GEN_EXACT.get(w):
            stolen[loc] += 1
    # a root that is the only right rendering of some word stays; pattern
    # conflicts with it are resolved by specialising the generated side
    return {loc for loc, n in stolen.items() if n and not right[loc]}


def droppable_roots(arch: int, E: emit.Emitter) -> set[str]:
    """Hand-written root constructors (file:line) every one of whose observed
    words the generated layer renders exactly."""
    import ctors as CT
    import nv

    # generated-only language from the same emission
    E.write(str(L / f"sass_gen_sm{arch}"))
    (
        L / ("sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc")
    ).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())
    fields_inc = "sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc"

    def rewrite():
        E.write(str(L / f"sass_gen_sm{arch}"))
        (L / fields_inc).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())

    BA.resolve_conflicts(E, arch, f"sass_gen_sm{arch}.slaspec", rewrite)
    errs = BA.compile_lang(arch)
    if errs:
        raise SystemExit(errs[:2000])
    glid = BA.register_language(arch)
    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    words = sorted(
        {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        | set(BA.corpus_words(arch))
    )
    hw = CT.ctors(f"SASS:LE:64:sm_{arch}", arch, words)
    ref = nv.decode_raw(arch, words)
    gen = [g for g in __import__("ghd").disasm(glid, arch, words)]
    ok_by_loc = collections.defaultdict(
        lambda: [0, 0, 0]
    )  # words, generated exact, hand-written exact
    for (htxt, locs), (k, t), g in zip(hw, ref, gen):
        if not locs or k != "ok":
            continue
        g = g.split("\u0001")[0]
        gexact = not g.startswith("<none>") and (
            gcheck.norm(g) == gcheck.norm(t) or gcheck.float_equiv(t, g)
        )
        hexact = gcheck.norm(htxt) == gcheck.norm(t) or gcheck.float_equiv(t, htxt)
        ok_by_loc[locs[0]][0] += 1
        ok_by_loc[locs[0]][1] += gexact
        ok_by_loc[locs[0]][2] += hexact
    drop = {loc for loc, (n, ge, he) in ok_by_loc.items() if n and ge >= he}
    GEN_EXACT.clear()
    for w, (k, t), g in zip(words, ref, gen):
        g = g.split("\u0001")[0]
        GEN_EXACT[w] = (
            k == "ok"
            and not g.startswith("<none>")
            and (gcheck.norm(g) == gcheck.norm(t) or gcheck.float_equiv(t, g))
        )
    WORDS[:] = words
    print(
        f"hand-written roots observed: {len(ok_by_loc)}; fully covered by generated: {len(drop)}"
    )
    drop_locs_observed[:] = list(ok_by_loc)
    return drop


def strip_roots(
    src: Path, dst: Path, covered: set[int], drop_locs: set[str] | None = None
) -> tuple[int, int]:
    """Copy src to dst, commenting out root constructors that the generated
    layer covers (by observed words when drop_locs is given, else by opcode)."""
    lines = src.read_text(errors="replace").splitlines()
    out, i, kept, dropped = [], 0, 0, 0
    while i < len(lines):
        if lines[i].startswith(":"):
            start = i
            depth, seen = 0, False
            while i < len(lines):
                ln = re.sub(r"#.*$", "", lines[i])
                depth += ln.count("{") - ln.count("}")
                seen = seen or "{" in ln
                i += 1
                if seen and depth == 0:
                    break
            block = lines[start:i]
            head = "\n".join(block).split("{", 1)[0]
            vals = {
                int(v, 16) for v in re.findall(r"op_full\s*=\s*0x([0-9A-Fa-f]+)", head)
            }
            if drop_locs is not None:
                loc = f"{src.name}:{start + 1}"
                hit = loc in drop_locs or (
                    loc not in drop_locs_observed and bool(vals and vals & covered)
                )
            else:
                hit = bool(vals and vals & covered)
            if hit:
                out.extend("#GEN# " + b for b in block)
                dropped += 1
            else:
                out.extend(block)
                kept += 1
        else:
            out.append(lines[i])
            i += 1
    dst.write_text("\n".join(out) + "\n")
    return kept, dropped


def main(arch: int):
    pkl = next(
        (a for a in sys.argv[2:] if not a.startswith("--")), f"models_sm{arch}.pkl"
    )
    R0 = pickle.load(open(BA.config.WORK / pkl, "rb"))  # local file written by batch.py

    def load():
        return R0

    E = BA.emit_arch(arch, load())
    covered = set() if "--keep-all" in sys.argv else form_ops(E, arch)
    drop_locs = droppable_roots(arch, E) if "--by-words" in sys.argv else None
    base, files, extra = HW[arch]
    inc = [base]
    tot = collections.Counter()
    for f in files:
        k, d = strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
        tot["kept"] += k
        tot["dropped"] += d
        inc.append(f"m{arch}_{f}")
    print(
        f"hand-written root constructors: kept {tot['kept']}, replaced {tot['dropped']}"
    )
    lid = f"SASS:LE:64:merged_sm{arch}"
    spec = L / f"sass_merged_sm{arch}.slaspec"

    def write_and_compile(Em):
        import subprocess

        for _ in range(8):
            Em.write(str(L / f"sass_gen_sm{arch}"))
            (
                L / ("sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc")
            ).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())
            spec.write_text(
                "".join(f'@include "{x}"\n' for x in inc)
                + f'@include "sass_gen_sm{arch}.sinc"\n'
            )
            p = subprocess.run(
                [str(G / "support" / "sleigh"), spec.name],
                cwd=L,
                capture_output=True,
                text=True,
            )
            out = p.stdout + p.stderr
            if "identical patterns" not in out or not Em.drop_identical(
                out, f"sass_gen_sm{arch}.sinc"
            ):
                break
        return "\n".join(
            ln
            for ln in (p.stdout + p.stderr).splitlines()
            if re.search(r"^Error|ERROR|onflict", ln)
        )

    ov = {}
    errs = write_and_compile(E)
    if "--transplant" in sys.argv and not errs:
        BA.HW_FILES[arch] = files
        _register(lid, arch)
        cw = BA.corpus_words(arch)
        own = BA.corpus_owners(arch, lid, L / f"sass_gen_sm{arch}.sinc", cw)
        print(f"{len(own)} of {len(cw)} corpus words owned by generated constructors")
        ov = BA.choose_semantics(arch, E, own)
        E = BA.emit_arch(arch, load(), ov)
        errs = write_and_compile(E)
    for _ in range(8):
        bad = sorted(
            {int(x) for x in re.findall(rf"sass_gen_sm{arch}\.sinc:(\d+)", errs)}
        )
        if not bad:
            break
        text = (L / f"sass_gen_sm{arch}.sinc").read_text().splitlines()
        drop = set()
        for ln in bad:
            for k in range(ln - 1, max(ln - 6, 0), -1):
                mm = re.match(r"^# (\S+): ", text[k - 1])
                if mm:
                    drop.add(mm.group(1))
                    break
        drop &= set(ov)
        if not drop:
            break
        print(f"falling back to generic semantics for {len(drop)} constructors")
        for t in drop:
            ov.pop(t)
        E = BA.emit_arch(arch, load(), ov)
        errs = write_and_compile(E)
    if errs:
        print(errs[:3000])
        return
    _register(lid, arch)
    if drop_locs is not None:
        for it in range(4):
            extra = intercepts(arch, lid) - drop_locs
            if not extra:
                break
            print(
                f"pass {it + 1}: {len(extra)} more hand-written roots intercept words the generated layer gets right"
            )
            drop_locs |= extra
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
            errs = write_and_compile(E)
            if errs:
                print(errs[:2000])
                return
    BA.resolve_conflicts(E, arch, spec.name, lambda: write_and_compile(E))
    errs = write_and_compile(E)
    if errs:
        print(errs[:2000])
        return
    _score(lid, arch, ov)


def _register(lid, arch):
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


def _score(lid, arch, ov):
    import zlib

    d = (L / f"sass_merged_sm{arch}.sla").read_bytes()
    print(
        f"merged .sla inflated {len(zlib.decompress(d[d.index(b'x'):]))/2**20:.2f} MiB; {len(ov)} transplanted bodies"
    )
    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    words = [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in recs
        if r.get("compute", True)
    ]
    rows = gcheck.check(lid, arch, words)
    c = collections.Counter(r[3] for r in rows)
    print(f"sm_{arch} merged: {dict(c)}  exact {100*c['exact']/max(1,len(rows)):.2f}%")
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(BA.config.WORK / f"check_merged_sm{arch}.json", "w"),
    )


if __name__ == "__main__":
    main(int(sys.argv[1]))
