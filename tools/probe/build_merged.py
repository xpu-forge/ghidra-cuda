"""Merged language: hand-written sub-tables + hand-written root constructors
for opcodes no generated form covers + generated constructors (with
hand-written semantics transplanted where available).

  python3 build_merged.py 80 [models.pkl] [--transplant]
"""

from __future__ import annotations

import collections
import copy
import json
import os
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
    90: (
        "sass_base.sinc",
        [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_volta.sinc",
            "sass_turing.sinc",
            "sass_hopper.sinc",
            "sass_misc.sinc",
        ],
        ['@define SPLIT_BRANCH_OFFSET "1"'],
    ),
    **{
        a: (
            "sass_base.sinc",
            [
                "sass_int.sinc",
                "sass_float.sinc",
                "sass_memory.sinc",
                "sass_control.sinc",
                "sass_volta.sinc",
                "sass_turing.sinc",
                "sass_hopper.sinc",
                "sass_blackwell.sinc",
                "sass_misc.sinc",
            ],
            ['@define SPLIT_BRANCH_OFFSET "1"', '@define P3A_BLACKWELL_ALU "1"'],
        )
        for a in (100, 101, 103, 120, 121)
    },
    75: (
        "sass_base.sinc",
        [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_volta.sinc",
            "sass_turing.sinc",
            "sass_misc.sinc",
        ],
        ['@define p3m_TURING_SEM "1"'],
    ),
    70: (
        "sass_base.sinc",
        [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_volta.sinc",
            "sass_misc.sinc",
        ],
        ['@define p3m_TURING_SEM "1"'],
    ),
    72: (
        "sass_base.sinc",
        [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_volta.sinc",
            "sass_misc.sinc",
        ],
        ['@define p3m_TURING_SEM "1"'],
    ),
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
for _a in (86, 87, 89):  # the Ampere/Ada languages share the sm_80 hand-written files
    HW[_a] = HW[80]
for _a in (50, 52):  # Maxwell: Pascal's hand-written grammar
    HW[_a] = HW[60]


def form_ops(E: emit.Emitter, arch: int = 80) -> set[int]:
    ops = set()
    for t, ws in E.samples.items():
        for w in ws:
            ops.add(w & 0xFFF if arch >= 70 else (w >> 48) & 0xFFFF)
    return ops


# Ghidra cannot load a .sla that inflates past 16 MiB.  The install adds
# constructors the build does not see (sass_gen_sm<arch>_x.sinc and the
# body patches), so a language with them builds against a lower limit:
# PROBE_SLA_RESERVE_MIB is what the install measured to add.
LIMIT_MIB = 15.5 - float(__import__("os").environ.get("PROBE_SLA_RESERVE_MIB", "0"))
drop_locs_observed: list = []
HW_RES: list = []  # (word, hand-written (text, locs), nvdisasm raw) per observed word
GEN_EXACT: dict = {}
GEN_NONE: dict = {}  # observed word -> the generated layer alone decodes it to nothing
WORDS: list = []


def sla_mib(arch: int) -> float:
    import zlib

    d = (L / f"sass_merged_sm{arch}.sla").read_bytes()
    return len(zlib.decompress(d[d.index(b"x") :])) / 2**20


def heavy_roots(files: list[str]) -> set[str]:
    """file:line of the hand-written IMAD root constructors, which cost the
    most .sla."""
    out = set()
    for f in files:
        for i, ln in enumerate((L / f).read_text(errors="replace").splitlines(), 1):
            if re.match(r'^:"IMAD[".^]', ln):
                out.add(f"{f}:{i}")
    return out


def same_mnemonic(txt: str, ref: str) -> bool:
    """A decode that names the instruction nvdisasm names, modifiers
    included (operands may differ): worth keeping over no decode at all."""
    if not txt or txt.startswith("<none>"):
        return False
    a, b = (model.strip_guard(x).split() for x in (txt, ref))
    return bool(a and b) and a[0] == b[0]


def intercepts(arch: int, lid: str) -> set[str]:
    """Hand-written roots that, in the merged language, take words the
    generated layer renders exactly, and render more of them wrong than right."""
    import ctors as CT
    import nv

    words = WORDS
    got = CT.ctors(lid, arch, words)
    ref = nv.decode_raw(arch, words)
    stolen, right = collections.Counter(), collections.Counter()
    rescued = collections.Counter()
    for w, (txt, locs), (k, t) in zip(words, got, ref):
        if not locs or k != "ok" or not locs[0].startswith(f"m{arch}_"):
            continue
        loc = locs[0][len(f"m{arch}_") :]
        ok = gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt)
        if ok:
            right[loc] += 1
        elif GEN_EXACT.get(w):
            stolen[loc] += 1
        if GEN_NONE.get(w) and same_mnemonic(txt, t):
            rescued[loc] += 1
    # a root that is the only decoder of some words counts them in its favour
    return {
        loc
        for loc, n in stolen.items()
        if (n > right[loc] + rescued[loc] if rescued[loc] else n >= right[loc])
    }


DRAWN: set = set()  # words drawn at random, not seen in compiled code


def droppable_roots(arch: int, E: emit.Emitter) -> set[str]:
    """Hand-written root constructors (file:line) every one of whose observed
    words the generated layer renders exactly."""
    import ctors as CT
    import nv

    # generated-only language from the same emission
    E.write(str(L / f"sass_gen_sm{arch}"))
    BA.write_fields(arch)
    errs = BA.compile_lang(arch)
    if errs:
        raise SystemExit(errs[:2000])
    glid = BA.register_language(arch)
    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    words = sorted(
        {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        | set(BA.corpus_words(arch))
        | set(BA.extra_words(arch))
    )
    # words drawn at random to widen the checks (variant -1) were never seen
    # in compiled code: a root is not kept for them alone
    drawn = {
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in recs
        if r.get("variant") == -1
    } - set(BA.corpus_words(arch))
    DRAWN.clear()
    DRAWN.update(drawn)
    hw = CT.ctors(f"SASS:LE:64:sm_{arch}", arch, words)
    ref = nv.decode_raw(arch, words)
    HW_RES[:] = list(zip(words, hw, ref))
    gen = [g for g in __import__("ghd").disasm(glid, arch, words)]
    ok_by_loc = collections.defaultdict(
        lambda: [0, 0, 0, 0]
    )  # words, generated exact, hand-written exact, decoded only by hand-written
    for w, (htxt, locs), (k, t), g in zip(words, hw, ref, gen):
        # reserved encodings nvdisasm prints as INVALIDn (12.6) or ???n (12.9) are not scored
        if not locs or k != "ok" or model.reserved(t) or w in drawn:
            continue
        g = g.split("\u0001")[0]
        gexact = not g.startswith("<none>") and (
            gcheck.norm(g) == gcheck.norm(t) or gcheck.float_equiv(t, g)
        )
        hexact = gcheck.norm(htxt) == gcheck.norm(t) or gcheck.float_equiv(t, htxt)
        ok_by_loc[locs[0]][0] += 1
        ok_by_loc[locs[0]][1] += gexact
        ok_by_loc[locs[0]][2] += hexact
        ok_by_loc[locs[0]][3] += g.startswith("<none>") and same_mnemonic(htxt, t)
    # replace a root only where the generated layer renders at least as many of
    # its words exactly and leaves none of them undecoded (the hand-written
    # p-code comes back through copies, see prefer_handwritten)
    drop = {
        loc
        for loc, (n, ge, he, lost) in ok_by_loc.items()
        if n and ge >= he and not lost
    }
    GEN_EXACT.clear()
    GEN_NONE.clear()
    for w, (k, t), g in zip(words, ref, gen):
        g = g.split("\u0001")[0]
        GEN_NONE[w] = k == "ok" and not model.reserved(t) and g.startswith("<none>")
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
    gcheck.for_arch(arch)
    if arch < 70:
        # the hand-written grammar has fields in several tokens
        import transplant as TP

        TP.MAIN[0] = "instr64"
    pkl = next(
        (a for a in sys.argv[2:] if not a.startswith("--")), f"models_sm{arch}.pkl"
    )
    R0 = pickle.load(open(BA.config.WORK / pkl, "rb"))  # local file written by batch.py
    BA.SRC[arch] = BA.config.WORK / pkl

    def load():
        return R0

    def gen_only(Em):
        BA._write_gen(arch, Em)
        return BA.compile_lang(arch)

    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    BA.INTERCEPT_WORDS[arch] = sorted(
        {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        | set(BA.corpus_words(arch))
        | set(BA.extra_words(arch))
    )
    E, errs = BA.resolve_clashes(
        arch, load(), None, gen_only, f"sass_gen_sm{arch}.slaspec"
    )
    if errs:
        raise SystemExit(errs[:2000])
    covered = set() if "--keep-all" in sys.argv else form_ops(E, arch)
    drop_locs = droppable_roots(arch, E) if "--by-words" in sys.argv else None
    if drop_locs is not None and (
        arch >= 100 or os.environ.get("PROBE_DROP_IMAD_ROOT")
    ):
        # the generic hand-written IMAD root costs ~14.5 MiB of .sla on its own;
        # on Blackwell (and where PROBE_DROP_IMAD_ROOT asks, as on sm_80 once its
        # templates leave no room) the generated IMAD forms replace it outright
        # so the language fits the 16 MiB limit
        for i, ln in enumerate(
            (L / "sass_int.sinc").read_text(errors="replace").splitlines()
        ):
            if ln.startswith(':"IMAD"^g_imad_mod'):
                drop_locs.add(f"sass_int.sinc:{i + 1}")
                drop_locs_observed.append(f"sass_int.sinc:{i + 1}")
    base, files, prelude = HW[arch]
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
        errs = _write_and_compile(Em)
        if not errs or not os.environ.get("PROBE_FOLD"):
            return errs
        # a fold that does not compile (its pins clash with the parent's
        # operand tables) is left out: its parent goes on the skip list
        import fold as F

        sk = BA.config.WORK / f"fold_skip_sass_gen_sm{arch}.txt"
        for _ in range(12):
            lines_ = [
                int(x) for x in re.findall(rf"sass_gen_sm{arch}\.sinc:(\d+)", errs)
            ]
            par, traced = F.parents_at(
                (L / f"sass_gen_sm{arch}.sinc").read_text(), lines_
            )
            if not par or not traced:
                break
            old = set(sk.read_text().split()) if sk.exists() else set()
            sk.write_text("\n".join(sorted(old | par)) + "\n")
            print(f"{len(par)} folds do not compile: left unfolded")
            errs = _write_and_compile(Em)
            if not errs:
                return errs
        # errors the folds do not explain: try without folding at all
        fold_re = os.environ.pop("PROBE_FOLD")
        e2 = _write_and_compile(Em)
        if e2:
            # not the folds: back to the folded grammar and its errors
            os.environ["PROBE_FOLD"] = fold_re
            return _write_and_compile(Em)
        print("folding left off: the folded grammar does not compile")
        return e2

    def _write_and_compile(Em):
        Em.write(str(L / f"sass_gen_sm{arch}"))
        BA.write_fields(arch)
        spec.write_text(
            "".join(f"{x}\n" for x in prelude)
            + "".join(f'@include "{x}"\n' for x in inc)
            + f'@include "sass_gen_sm{arch}.sinc"\n'
        )
        import subprocess

        p = subprocess.run(
            [str(G / "support" / "sleigh"), spec.name],
            cwd=L,
            capture_output=True,
            text=True,
        )
        return "\n".join(
            ln
            for ln in (p.stdout + p.stderr).splitlines()
            if re.search(r"^Error|ERROR|onflict|constructor from", ln)
        )

    def settle(ov):
        """Emit and compile; bodies that do not compile fall back to the
        generic semantics."""
        E, errs = BA.resolve_clashes(arch, load(), ov, write_and_compile)
        for _ in range(8):
            bad = sorted(
                {int(x) for x in re.findall(rf"sass_gen_sm{arch}\.sinc:(\d+)", errs)}
            )
            if not bad:
                break
            text = (L / f"sass_gen_sm{arch}.sinc").read_text().splitlines()
            drop = set()
            skipped = len(BA.SKIP)
            nbad = len(_TP().BAD_CLONES)
            bad = _drop_bad_clones(bad, text, ov, drop)
            for ln in bad:
                for k in range(ln - 1, max(ln - 6, 0), -1):
                    mm = re.match(r"^# (\S+): ", text[k - 1])
                    if mm and "%" in mm.group(1):
                        # a form's copy of an ancestor's copy: only that
                        # constructor goes (by its head, as for clashes)
                        BA.SKIP.add(text[k].split(" { build pred_exec;", 1)[0])
                        break
                    if mm:
                        drop.add(mm.group(1))
                        break
            for t in [x for x in drop if "@" in x]:
                base, k = _copy_of(t)
                if base in BA.HWCOPY and int(k) < len(BA.HWCOPY[base]):
                    BA.HWCOPY[base][int(k)] = None
                    BA.HWCOPY_REFUSED.add((base, BA.HWCOPY_LOC[base][int(k)]))
            for base in list(BA.HWCOPY):
                keep = [i for i, c in enumerate(BA.HWCOPY[base]) if c is not None]
                BA.HWCOPY_LOC[base] = [BA.HWCOPY_LOC[base][i] for i in keep]
                BA.HWCOPY[base] = [BA.HWCOPY[base][i] for i in keep]
            copies = {x for x in drop if "@" in x}
            drop &= set(ov)
            if (
                not drop
                and not copies
                and len(BA.SKIP) == skipped
                and len(_TP().BAD_CLONES) == nbad
            ):
                break
            print(f"falling back to generic semantics for {len(drop)} constructors")
            for ln in [x for x in errs.splitlines() if "sass_gen_sm" in x][:3]:
                print("   ", ln[:300])
                mm = re.search(r"constructor at sass_gen_sm\d+\.sinc:(\d+)", ln)
                if mm:  # the constructor as it failed, for the record
                    k = int(mm.group(1))
                    print("     ", " ".join(text[k - 2 : k + 6])[:1500])
            for t in drop:
                ov.pop(t)
                # the next round offers the form its next hand-written body
                BA.CHOICE[t] = BA.CHOICE.get(t, 0) + 1
            E, errs = BA.resolve_clashes(arch, load(), ov, write_and_compile)
        return E, errs

    ov = {}
    E, errs = settle(ov)
    if not errs and drop_locs is not None and sla_mib(arch) > LIMIT_MIB:
        # Ghidra cannot load the language at all: the kept hand-written IMAD
        # roots go before anything needs to decode with it
        heavy = heavy_roots(files) - drop_locs
        print(
            f"merged .sla {sla_mib(arch):.2f} MiB is over {LIMIT_MIB} MiB: "
            f"dropping {len(heavy)} kept IMAD roots first"
        )
        drop_locs |= heavy
        for f in files:
            strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
        E, errs = settle(ov)
        print(f"merged .sla {sla_mib(arch):.2f} MiB")
    if "--transplant" in sys.argv and not errs:
        BA.HW_FILES[arch] = files
        _register(lid, arch)
        # with room in the .sla, any form may be split, not only those of
        # compiled code
        BA.SPLIT_ALL[0] = sla_mib(arch) < LIMIT_MIB / 2
        for _ in range(6):
            ov = semantics_round(arch, lid, E)
            before = dict(BA.SPLIT_BEFORE)
            E, errs = settle(ov)
            if not errs and sla_mib(arch) > LIMIT_MIB:
                print(
                    f"splitting {len(BA.SPLIT) - len(before)} forms makes the .sla "
                    f"{sla_mib(arch):.2f} MiB: not split"
                )
                BA.SPLIT.clear()
                BA.SPLIT.update(before)
                if BA.SPLIT_ALL[0]:
                    BA.SPLIT_ALL[0] = False
                    continue
                E, errs = settle(ov)
                break
            # forms split per value of a group get their semantics next round
            if errs or BA.SPLIT == before:
                break
    if errs:
        print(errs[:3000])
        return
    _register(lid, arch)
    if arch < 70:
        # 64-bit words: a kept hand-written root SLEIGH cannot order against
        # a generated form gives the form the words both match
        for _ in range(3):
            if not BA.order_hw_overlaps(arch, E, spec.name, lid):
                break
            E, errs = settle(ov)
            if errs:
                print(errs[:3000])
                return
    if drop_locs is not None:
        for it in range(4):
            more = intercepts(arch, lid) - drop_locs
            if not more:
                break
            print(
                f"pass {it + 1}: {len(more)} more hand-written roots intercept words the generated layer gets right"
            )
            drop_locs |= more
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
            errs = write_and_compile(E)
            if errs:
                print(errs[:2000])
                return
        drop_locs = restore_roots(
            arch, lid, drop_locs, files, covered, E, write_and_compile
        )
        if sla_mib(arch) > LIMIT_MIB:
            # give up the kept hand-written IMAD roots and report what it costs
            heavy = heavy_roots(files) - drop_locs
            before = exact_count(arch, lid)[0]
            print(
                f"merged .sla {sla_mib(arch):.2f} MiB is over {LIMIT_MIB} MiB: "
                f"dropping {len(heavy)} kept IMAD roots"
            )
            drop_locs |= heavy
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
            errs = write_and_compile(E)
            if errs:
                print(errs[:2000])
                return
            after = exact_count(arch, lid)[0]
            print(f"observed words exact: {before} -> {after}")
    if os.environ.get("PROBE_FOLD"):
        # keep only the value-alias folds (fold.py) that leave every word
        # rendering and acting as unfolded; later writes read the skip list
        import fold_check as FC

        def refold():
            nonlocal E
            E, errs_ = settle(ov)
            return errs_

        try:
            FC.settle_folds(
                arch,
                sorted(set(BA.INTERCEPT_WORDS[arch]) | set(BA.sem_words(arch))),
                refold,
            )
        except SystemExit as e:
            print(f"folding left off: {str(e)[:300]}")
            os.environ.pop("PROBE_FOLD", None)
        errs = write_and_compile(E)
        if errs:
            print(errs[:2000])
            return
        print(f"after folding: merged .sla {sla_mib(arch):.2f} MiB")
    if sla_mib(arch) > LIMIT_MIB:
        print(f"merged .sla {sla_mib(arch):.2f} MiB is still over {LIMIT_MIB} MiB")
    if "--transplant" in sys.argv:
        E, ov = check_semantics(arch, lid, E, ov, settle)
        if drop_locs is not None:
            E, ov = (prefer_handwritten_sm100 if arch >= 100 else prefer_handwritten)(
                arch, lid, E, ov, settle, drop_locs, files, covered
            )
    if drop_locs is not None and arch < 100:
        keep_decoders(arch, lid, drop_locs, files, covered, E, write_and_compile)
    if "--transplant" in sys.argv:
        if arch >= 100:
            # the sample and random words first: a float form wrong only in
            # some rounding modes is split there, not made generic whole
            # (sm_100's FFMA and FADD on .RM); then every field value
            E, ov = last_differences(arch, lid, ov, settle, E)
            E, ov = no_wrong_bodies(arch, lid, E, ov, settle)
        else:
            gen0 = set(BA.GENERIC)
            E, ov = last_differences(arch, lid, ov, settle, E)
            if arch < 70 and drop_locs is not None and set(BA.GENERIC) - gen0:
                # (sm_5x/6x) forms the last check left generic may still take
                # copies of the hand-written roots that render their words
                E, ov = prefer_handwritten(
                    arch, lid, E, ov, settle, drop_locs, files, covered
                )
                E, ov = last_differences(arch, lid, ov, settle, E)
        E, ov = unsplit_worse(arch, lid, E, ov, settle)
        if drop_locs is not None and arch < 100:
            keep_exact_roots(arch, lid, drop_locs, files, covered, E, write_and_compile)
    _score(lid, arch, ov)


def _copy_of(tag: str) -> tuple[str, str]:
    """(form, k) of a root copy tag form@k; a piece's copy of its ancestor's
    (piece%ancestor@k) and a renamed copy (x~form@k) are the form's copy k."""
    base, k = tag.rsplit("@", 1)
    return base.split("~")[-1].split("%")[-1], k


def _TP():
    import transplant as TP

    return TP


def _drop_bad_clones(bad: list, text: list, ov: dict, drop: set) -> list:
    """Error lines in a copied hand-written sub-table (transplant.CLONES,
    sm_5x/6x): the copy goes, and the bodies and root copies that read it
    with it (their forms keep generic semantics).  Returns the other lines."""
    import transplant as TP

    if not TP.CLONES:
        return bad
    rest = []
    for ln in bad:
        head = re.match(r"^(\w+):", text[ln - 1]) if ln <= len(text) else None
        if not head or head.group(1) not in TP.CLONES:
            rest.append(ln)
            continue
        name = head.group(1)
        TP.BAD_CLONES.add(name)
        rx = re.compile(rf"(?<![A-Za-z0-9_]){re.escape(name)}(?![A-Za-z0-9_])")
        for t, v in ov.items():
            if v and rx.search(v[0] + " " + " ".join(v[1])):
                drop.add(t)
        for t, cs in BA.HWCOPY.items():
            for k, c in enumerate(cs):
                if c is not None and rx.search(c[0] + " " + c[1]):
                    cs[k] = None
                    BA.HWCOPY_REFUSED.add((t, BA.HWCOPY_LOC[t][k]))
        for t in [t for t, cs in BA.HWCOPY.items() if None in cs]:
            keep = [i for i, c in enumerate(BA.HWCOPY[t]) if c is not None]
            BA.HWCOPY_LOC[t] = [BA.HWCOPY_LOC[t][i] for i in keep]
            BA.HWCOPY[t] = [BA.HWCOPY[t][i] for i in keep]
        print(f"   copied sub-table {name} does not compile: left out")
    return rest


SPLIT_BY_MODE = {"MUFU", "VOTE", "VOTEU"}
MODE_SPLITS: set = set()  # forms split by split_by_mode


ROUNDING = {"", ".RN", ".RM", ".RP", ".RZ"}


def _rounding_values(g) -> set:
    return {x for segs in g.values.values() for x in segs}


def _is_rounding(m, bits) -> bool:
    g = next((g for g in m.groups if tuple(g.bits) == tuple(bits)), None)
    return g is not None and bool(g.values) and _rounding_values(g) <= ROUNDING


def _rounding_group(m, ws, oks):
    """The rounding-mode group of a float form whose body is right on every
    word of some mode and wrong on some word of another (DMUL: right for
    round-to-nearest, the hand-written body ignoring .RP): splitting it keeps
    the right modes' body, where _splitting_group asks every mode to be
    uniform."""
    for g in m.groups:
        if g.numeric is not None or not g.bits or not g.values:
            continue
        if not _rounding_values(g) <= ROUNDING or len(_rounding_values(g)) < 2:
            continue
        by: dict = {}
        for w, ok in zip(ws, oks):
            by.setdefault(model.group_value(w, g.bits), []).append(ok)
        if any(all(x) for x in by.values()) and any(not all(x) for x in by.values()):
            return tuple(g.bits)
    return None


def split_by_mode(E, t, checked, bare_only=False, rounding_only=False) -> bool:
    """Split form t by the mode group whose value decides whether its body is
    right, and with it every descendant form that has the same group (each
    piece of t fixes the group, and a child must stay a special case of the
    piece it falls in).  rounding_only: only by a float form's rounding mode,
    before the form gives up its body for the next one.  True when split."""
    m = E.models.get(t) if E is not None else None
    if m is None or t in BA.SPLIT or t not in checked:
        return False
    ws_, oks = zip(*checked[t])
    if rounding_only:
        bits = _rounding_group(m, ws_, oks)
    else:
        bits = BA._splitting_group(m, list(ws_), list(oks)) or _rounding_group(
            m, ws_, oks
        )
    if bits is None:
        return False
    if bare_only and _is_rounding(m, bits):
        pass  # a float form's rounding mode: four pieces, cheap in the .sla
    elif bare_only:
        # only the function of MUFU and the mode of VOTE, whose hand-written
        # bodies are one user operation per value (MufuCos, VoteAll):
        # splitting every form out of bodies costs too much .sla and moves
        # words between overlapping forms
        if model.base_mnem(m.text).split(".")[0] not in SPLIT_BY_MODE:
            return False
        g = next(g for g in m.groups if tuple(g.bits) == tuple(bits))
        vals = [x for segs in g.values.values() for x in segs]
        if not vals or any(x == "" or x.startswith(".") for x in vals):
            return False
    BA.SPLIT[t] = bits
    MODE_SPLITS.add(t)
    for t2, m2 in E.models.items():
        if (
            t2.startswith(t + ".")
            and t2 not in BA.SPLIT
            and any(tuple(g.bits) == tuple(bits) for g in m2.groups)
        ):
            BA.SPLIT[t2] = bits
            MODE_SPLITS.add(t2)
    return True


def last_differences(arch, lid, ov, settle, E=None):
    """A wrong body never ships.  Forms still acting differently from the
    hand-written grammar after the last rounds, on the observed words, the
    forms' sample words or random words of the probed forms
    ($PROBE_WORK/seeds/semwords_sm<arch>.jsonl): a form whose body is right
    for some values of a modifier group and wrong for others is split by
    that group once; whatever still differs keeps generic semantics, and
    copies of hand-written roots that differ are withdrawn."""
    sinc = L / f"sass_gen_sm{arch}.sinc"
    sem = BA.sem_words(arch)
    split_done: set = set()
    # a split must not make a word render worse: its pieces can outrank an
    # alias child of the unsplit form (RED [UR32] printed [RZ.U32+UR32])
    base_ok = exact_count(arch, lid)[1]
    for it in range(6):
        words = list(BA.INTERCEPT_WORDS[arch]) + sem
        if E is not None:
            words += [w for t in E.tags for w in E.samples.get(t, [])]
        checked, differ = BA.verify_semantics(arch, lid, sinc, words)
        if not differ:
            break
        nsplit = 0
        round_splits: set = set()
        if it < 3 and E is not None:
            for t in differ:
                if t in split_done:
                    continue
                before = set(BA.SPLIT)
                if split_by_mode(E, t, checked):
                    split_done |= set(BA.SPLIT) - before
                    round_splits |= set(BA.SPLIT) - before
                    nsplit += 1
        print(
            f"{len(differ)} forms still act differently: "
            f"{nsplit} split by a group, the rest generic"
        )
        with open(BA.config.WORK / f"generic_sm{arch}.txt", "a") as log:
            log.write(f"round {it}: " + " ".join(sorted(differ)) + "\n")
        for t in differ:
            if t in split_done and t in BA.SPLIT and nsplit:
                continue
            if "@" in t:
                base, k = t.split("%")[-1].rsplit("@", 1)
                if base in BA.HWCOPY and int(k) < len(BA.HWCOPY[base]):
                    BA.HWCOPY_REFUSED.add((base, BA.HWCOPY_LOC[base][int(k)]))
                    BA.HWCOPY[base][int(k)] = None
                continue
            # a piece's copy of its ancestor's body (piece%ancestor) has no
            # body of its own: the piece and the ancestor both go generic
            for x in t.split("%"):
                BA.GENERIC.add(x)
                ov.pop(x, None)
        for base in list(BA.HWCOPY):
            keep = [i for i, c in enumerate(BA.HWCOPY[base]) if c is not None]
            BA.HWCOPY_LOC[base] = [BA.HWCOPY_LOC[base][i] for i in keep]
            BA.HWCOPY[base] = [BA.HWCOPY[base][i] for i in keep]
        E, errs = settle(ov)
        if errs:
            raise SystemExit(errs[:2000])
        if round_splits:
            ok = exact_count(arch, lid)[1]
            worse = sum(1 for a, b in zip(base_ok, ok) if a and not b)
            if worse:
                print(
                    f"splitting {len(round_splits)} forms renders {worse} words worse: "
                    "not split, generic instead"
                )
                for t in round_splits:
                    BA.SPLIT.pop(t, None)
                    MODE_SPLITS.discard(t)
                    split_done.discard(t)
                    BA.GENERIC.add(t)
                    ov.pop(t, None)
                E, errs = settle(ov)
                if errs:
                    raise SystemExit(errs[:2000])
    else:
        raise SystemExit("forms still act differently after the last round")
    # a split none of whose pieces kept a body only costs .sla: undo it
    if E is not None:
        undo = []
        for t in sorted(MODE_SPLITS & set(BA.SPLIT)):
            pieces = [x for x in E.tags if x.startswith(t + "[")]
            if pieces and not any(x in ov for x in pieces):
                undo.append(t)
        if undo:
            for t in undo:
                del BA.SPLIT[t]
                BA.GENERIC.add(t)
                ov.pop(t, None)
            print(f"{len(undo)} splits undone: no piece kept a body")
            E, errs = settle(ov)
            if errs:
                raise SystemExit(errs[:2000])
            _c, differ = BA.verify_semantics(
                arch, lid, sinc, list(BA.INTERCEPT_WORDS[arch]) + sem
            )
            if differ:
                raise SystemExit(f"{len(differ)} forms differ after undoing splits")
    return E, ov


def unsplit_worse(arch, lid, E, ov, settle):
    """A word an earlier round's split renders worse than nvdisasm (a piece
    outranks an alias child of the unsplit form: RED [UR32] printed
    [RZ.U32+UR32]): the split of the form whose piece decodes it is undone,
    the form keeping generic semantics, where that renders more words
    exactly.  Generic is acceptable, wrong text isn't."""
    import ctors as CT

    sinc = L / f"sass_gen_sm{arch}.sinc"
    n0, ok = exact_count(arch, lid)
    bad = [w for (w, _, _), k in zip(HW_RES, ok) if not k]
    if not bad:
        return E, ov
    text = sinc.read_text().splitlines()
    tag_at = {}
    for i, ln in enumerate(text, 1):
        mm = re.match(r"^# (\S+): ", ln)
        if mm:
            tag_at[i + 1] = mm.group(1)
    split_of = []
    for _txt, locs in CT.ctors(lid, arch, bad):
        if not locs or not locs[0].startswith(sinc.name + ":"):
            continue
        tag = tag_at.get(int(locs[0].split(":")[1]), "")
        tag = re.split(r"[!@%]", tag)[0]
        while (mm := re.match(r"^(.*)\[[^\]]*\]$", tag)) is not None:
            tag = mm.group(1)
            if tag not in BA.SPLIT:
                continue
            # a child's split is its parent's, passed down by the emitter:
            # undo it where it starts
            top = tag
            while "." in top and BA.SPLIT.get(top.rsplit(".", 1)[0]) == BA.SPLIT[tag]:
                top = top.rsplit(".", 1)[0]
            if top not in split_of:
                split_of.append(top)
    for t in split_of:
        if t not in BA.SPLIT:
            continue
        bits = BA.SPLIT[t]
        group = [
            x
            for x in list(BA.SPLIT)
            if (x == t or x.startswith(t + ".")) and BA.SPLIT[x] == bits
        ]
        for x in group:
            BA.SPLIT.pop(x)
        was_generic = {x for x in group if x in BA.GENERIC}
        was_mode = {x for x in group if x in MODE_SPLITS}
        saved = {
            x: ov[x]
            for x in list(ov)
            if any(x == g or x.startswith(g + "[") for g in group)
        }
        for x in saved:
            ov.pop(x)
        for x in group:
            BA.NOSPLIT.add(x)
            BA.GENERIC.add(x)
            MODE_SPLITS.discard(x)
        E, errs = settle(ov)
        n1 = None if errs else exact_count(arch, lid)[0]
        if n1 is not None and n1 > n0:
            _c, differ = BA.verify_semantics(
                arch, lid, sinc, list(BA.INTERCEPT_WORDS[arch]) + BA.sem_words(arch)
            )
            if not differ:
                print(
                    f"{t}: split undone ({len(group)} forms), {n1 - n0} more words exact"
                )
                n0 = n1
                continue
        for x in group:
            BA.SPLIT[x] = bits
            BA.NOSPLIT.discard(x)
            if x not in was_generic:
                BA.GENERIC.discard(x)
        MODE_SPLITS.update(was_mode)
        ov.update(saved)
        E, errs = settle(ov)
        if errs:
            raise SystemExit(errs[:2000])
    return E, ov


def keep_decoders(arch, lid, drop_locs, files, covered, E, write_and_compile):
    """Forms left out late (clashes, impossible patterns, copies) can leave an
    observed word that a replaced hand-written root decoded with no decode
    at all, which cuts the decompiler's flow there: those roots come back,
    unless that costs words elsewhere and no compiled code needs them."""
    import ctors as CT

    real = set(BA.corpus_words(arch))
    for _ in range(3):
        words = [w for w, _, _ in HW_RES]
        back: dict = {}
        for (w, (htxt, locs), (k, t)), (_txt, ls) in zip(
            HW_RES, CT.ctors(lid, arch, words)
        ):
            if k != "ok" or "INVALID" in t or ls or not locs:
                continue
            if locs[0] in drop_locs and same_mnemonic(htxt, t):
                back[locs[0]] = back.get(locs[0], False) or w in real
        if not back:
            break
        before = exact_count(arch, lid)[0]
        for f in files:
            strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs - set(back))
        errs = write_and_compile(E)
        after = exact_count(arch, lid)[0] if not errs else -1
        if after < before:
            # only roots compiled code needs are worth words elsewhere
            back = {loc: r for loc, r in back.items() if r}
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs - set(back))
            errs = write_and_compile(E)
            after = exact_count(arch, lid)[0] if not errs else -1
        print(
            f"{len(back)} replaced roots put back: no form decodes some of their "
            f"words (observed words exact {before} -> {after})"
        )
        if errs or not back:
            break
        drop_locs -= set(back)
    for f in files:
        strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
    errs = write_and_compile(E)
    if errs:
        print(errs[:2000])
    return drop_locs


def keep_exact_roots(arch, lid, drop_locs, files, covered, E, write_and_compile):
    """The build's last word on text: an observed word the hand-written
    grammar renders exactly and the merged grammar does not (a generated
    piece outranking the alias children that print IMAD.MOV) gets back the
    replaced root that decoded it.  One root at a time, most words first:
    each is kept only when the language still loads (all of them at once
    can inflate the .sla past what Ghidra reads) and more observed words
    render exactly."""
    import ctors as CT

    before, ok = exact_count(arch, lid)
    words = [w for w, _, _ in HW_RES]
    count: collections.Counter = collections.Counter()
    for (w, (htxt, locs), (k, t)), (_txt, ls), good in zip(
        HW_RES, CT.ctors(lid, arch, words), ok
    ):
        if good or k != "ok" or model.reserved(t) or not locs:
            continue
        if not (gcheck.norm(htxt) == gcheck.norm(t) or gcheck.float_equiv(t, htxt)):
            continue
        if locs[0] in drop_locs:
            count[locs[0]] += 1
    kept = 0
    for loc, n in count.most_common(12):
        for f in files:
            strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs - {loc})
        errs = write_and_compile(E)
        try:
            after = exact_count(arch, lid)[0] if not errs else -1
        except RuntimeError as e:
            print(f"{loc}: the language with this root back does not load: {e}"[:600])
            after = -1
        if after > before:
            print(
                f"{loc}: replaced root put back, observed words exact {before} -> {after}"
            )
            drop_locs.discard(loc)
            before = after
            kept += 1
    for f in files:
        strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
    errs = write_and_compile(E)
    if errs:
        raise SystemExit(errs[:2000])
    print(f"{kept} of {len(count)} replaced roots that render words exactly put back")
    return drop_locs


def no_wrong_bodies(arch: int, lid: str, E, ov: dict, settle):
    """A wrong body never ships: whatever still acts differently from the
    hand-written grammar on the observed or random check words falls back to
    generic semantics."""
    sinc = L / f"sass_gen_sm{arch}.sinc"
    last: set = set()
    for it in range(4):
        words = list(BA.INTERCEPT_WORDS[arch]) + [
            w for t in E.tags for w in E.samples.get(t, [])
        ]
        words += BA.value_words(E)
        _c, bad = BA.verify_semantics(arch, lid, sinc, words)
        if not bad:
            break
        if set(bad) == last:
            # making them generic changed nothing: another round (an hour
            # on Blackwell) would only find them again
            print(
                f"the same {len(bad)} forms act differently again: {sorted(bad)[:20]}"
            )
            break
        last = set(bad)
        # a float form wrong only in some rounding modes (FFMA, FADD on .RM)
        # is split by its mode once, while a later round still checks the
        # pieces; the modes it is right in keep the body
        split = {
            t
            for t in bad
            if it < 2 and "@" not in t and split_by_mode(E, t, _c, rounding_only=True)
        }
        print(
            f"{len(bad)} forms still act differently: {len(split)} split by rounding mode, "
            f"the rest generic: {sorted(set(bad) - split)}"
        )
        for t in bad:
            if t in split:
                continue
            if "@" in t:
                # a copy of a hand-written root's body: withdraw the copy
                b, k = _copy_of(t)
                if b in BA.HWCOPY and int(k) < len(BA.HWCOPY[b]):
                    BA.HWCOPY_REFUSED.add((b, BA.HWCOPY_LOC[b][int(k)]))
                    BA.HWCOPY[b][int(k)] = None
                continue
            BA.GENERIC.add(t)
            ov.pop(t, None)
        for b in list(BA.HWCOPY):
            keep = [i for i, c in enumerate(BA.HWCOPY[b]) if c is not None]
            BA.HWCOPY_LOC[b] = [BA.HWCOPY_LOC[b][i] for i in keep]
            BA.HWCOPY[b] = [BA.HWCOPY[b][i] for i in keep]
        E, errs = settle(ov)
        if errs:
            raise SystemExit(errs[:2000])
    return E, ov


def prefer_handwritten(arch, lid, E, ov, settle, drop_locs, files, covered):
    """The decompiler must not lose what the hand-written grammar gave it.
    Where a generated form with generic semantics takes words that a
    hand-written root renders exactly, the form gets a copy restricted to
    that root's pattern, carrying the root's own body over the root's own
    operand sub-tables (as hidden operands): its text stays the generated
    one, its p-code is the hand-written one.  A root gets a copy only when
    it renders every observed or sampled word of the form it decodes
    exactly.  A copy that costs any observed word its exact rendering, or
    whose p-code differs, is removed."""
    import ctors as CT
    import nv
    import pcode_check as PC
    import transplant as TP

    sinc = L / f"sass_gen_sm{arch}.sinc"
    hw_lang = f"SASS:LE:64:sm_{arch}"
    hw_words = [w for w, _, _ in HW_RES]
    base_ok = exact_count(arch, lid)[1]
    lib = TP.Library(L, files)
    refused: set = set()  # (tag, root) pairs that lost words or failed
    whole: dict = {}  # tag -> root whose body and pattern the form itself took
    own0 = BA.corpus_owners(arch, lid, sinc, hw_words)
    cw = set(BA.corpus_words(arch))
    for it in range(6):
        gen_tags = [t for t in E.tags if t not in ov]
        words = sorted(
            set(BA.INTERCEPT_WORDS[arch])
            | {w for t in gen_tags for w in E.samples.get(t, [])}
        )
        words = sorted(set(words) | _siblings(arch, lid, E, words))
        own = BA.corpus_owners(arch, lid, sinc, words)
        ref = nv.decode_raw(arch, words)
        gp = PC.pcode(lid, arch, words)
        hw = CT.ctors(hw_lang, arch, words)
        by = collections.defaultdict(lambda: collections.defaultdict(list))
        n_hw = 0
        for w, (k, t), (gt, gops), (ht, hl) in zip(words, ref, gp, hw):
            tag = own.get(w)
            if tag is not None and "%" in tag:
                tag = tag.split("%")[0]  # a form's copy of an ancestor's copy
            if k != "ok" or "INVALID" in t or tag is None or "@" in tag:
                continue
            if not PC.is_generic(gops) or not hl:
                continue
            n = gcheck.norm(t)
            if not (gcheck.norm(gt) == n or gcheck.float_equiv(t, gt)):
                continue
            hx = gcheck.same_meaning(t, ht)
            n_hw += hx
            by[tag][hl[0]].append((w, hx))
        added = 0
        mixed = {}
        new_whole: set = set()
        new_copies: list = []
        adds: list = []  # applied below, as many as still build and fit
        for tag, roots in by.items():
            # one root renders every generic word of the form right: the form
            # itself takes the root's body, its pattern narrowed by the root's
            # (a copy would have the same pattern when the form's lies within
            # the root's, which SLEIGH refuses)
            if (
                len(roots) == 1
                and tag not in whole
                and tag not in ov
                and (tag, "*") not in refused
            ):
                ((loc, rows),) = roots.items()
                rp = lib.root_parts(loc)
                if rp is not None and all(hx for _, hx in rows):
                    pat, hbody = rp
                    adds.append(
                        (
                            "whole",
                            tag,
                            (hbody, [f"({pat})"]),
                            loc,
                            len(rows) + 1000 * sum(w in cw for w, _ in rows),
                        )
                    )
                    added += 1
                    continue
            for loc, rows in roots.items():
                xs = [hx for _, hx in rows]
                if not any(xs):
                    continue
                c = lib.by_loc.get(loc)
                if (
                    c is None
                    or (tag, loc) in refused
                    or (tag, loc) in BA.HWCOPY_REFUSED
                ):
                    mixed.setdefault(tag, []).append((loc, sum(xs), len(xs)))
                    continue
                if loc in BA.HWCOPY_LOC.get(tag, []):
                    continue
                # where the root renders only some of the form's words right,
                # the copies are restricted to the values of a group of the
                # form for which it does
                variants = [{}]
                if all(xs) and len(roots) > 1 and E.models.get(tag) is not None:
                    # the form's other words reach other roots (BSSY's B11 and
                    # up, which the hand-written grammar does not decode): a
                    # copy with the root's pattern alone may be no narrower
                    # than the form as SLEIGH sees it, so restrict it to the
                    # values of a group this root's words take
                    m = E.models[tag]
                    rows_all = [
                        (w, hx and lc == loc)
                        for lc, rs in roots.items()
                        for w, hx in rs
                    ]
                    g = _uniform_group(m, rows_all)
                    if g is not None:
                        bits, good = g
                        variants = [
                            {b: (v >> k) & 1 for k, b in enumerate(bits)} for v in good
                        ]
                    else:
                        variants = _word_variants(
                            m, rows_all, cw, mods_only=arch < 70
                        ) or [{}]
                if not all(xs):
                    m = E.models.get(tag)
                    g = _uniform_group(m, rows) if m is not None else None
                    if g is not None:
                        bits, good = g
                        variants = [
                            {b: (v >> k) & 1 for k, b in enumerate(bits)} for v in good
                        ]
                    else:
                        # no one group separates them: one narrow copy per
                        # combination of enumerated values that compiled
                        # code uses and the root renders right
                        variants = (
                            _word_variants(m, rows, cw, mods_only=arch < 70)
                            if m is not None
                            else []
                        )
                        if not variants:
                            mixed.setdefault(tag, []).append((loc, sum(xs), len(xs)))
                            continue
                rp = lib.root_parts(loc)
                if rp is None:
                    mixed.setdefault(tag, []).append((loc, sum(xs), len(xs)))
                    continue
                pat, body = rp[0], rp[1].replace("build pred_exec;", "")
                for vb in variants:
                    adds.append(
                        (
                            "copy",
                            tag,
                            (f"({pat})", body, vb),
                            loc,
                            sum(xs) + 1000 * sum(w in cw for w, hx in rows if hx),
                        )
                    )
                    added += 1
        print(
            f"generic words the hand-written grammar renders exactly: {n_hw}; "
            f"{added} copies on hand-written roots added; {len(mixed)} forms "
            "with roots that also render some of their words differently"
        )
        (BA.config.TMP / f"prefer_hw_sm{arch}_{it}.json").write_text(
            json.dumps({"mixed": mixed}, indent=1)
        )
        if not added:
            break
        snap = (
            dict(ov),
            dict(whole),
            {k: list(v) for k, v in BA.HWCOPY.items()},
            {k: list(v) for k, v in BA.HWCOPY_LOC.items()},
        )

        def apply(sel):
            """The additions `sel` (indices into adds) on top of the state
            before them; returns (E, errs, name -> index)."""
            ov.clear()
            ov.update(snap[0])
            whole.clear()
            whole.update(snap[1])
            BA.HWCOPY.clear()
            BA.HWCOPY.update({k: list(v) for k, v in snap[2].items()})
            BA.HWCOPY_LOC.clear()
            BA.HWCOPY_LOC.update({k: list(v) for k, v in snap[3].items()})
            new_whole.clear()
            new_copies.clear()
            names = {}
            for i in sel:
                kind, tag, val, loc, _n = adds[i]
                if kind == "whole":
                    ov[tag] = val
                    whole[tag] = loc
                    new_whole.add(tag)
                    names[tag] = i
                else:
                    k = len(BA.HWCOPY.get(tag, []))
                    new_copies.append((tag, k))
                    BA.HWCOPY.setdefault(tag, []).append(val)
                    BA.HWCOPY_LOC.setdefault(tag, []).append(loc)
                    names[f"{tag}@{k}"] = i
            E2, errs2 = settle(ov)
            if not errs2 and sla_mib(arch) > LIMIT_MIB:
                errs2 = f"merged .sla {sla_mib(arch):.2f} MiB"
            return E2, errs2, names

        def culprits(errs2, names):
            """Additions named at the lines SLEIGH reports."""
            text = sinc.read_text().splitlines()
            out = set()
            for ln in {int(x) for x in re.findall(rf"{sinc.name}:(\d+)", errs2)}:
                for k in range(ln - 1, max(ln - 6, 0), -1):
                    mm = (
                        re.match(r"^# (\S+): ", text[k - 1])
                        if k - 1 < len(text)
                        else None
                    )
                    if mm:
                        if mm.group(1).split("!")[0] in names:
                            out.add(names[mm.group(1).split("!")[0]])
                        break
            return out

        # the additions that fix the most words first; those SLEIGH refuses
        # are dropped by name, and while the .sla does not fit, the fewest
        # from the end (bisection)
        # compiled code's words first: the .sla rarely fits them all
        # the hand-written IMAD roots' patterns are what costs the .sla most:
        # copies on them go last
        heavy = heavy_roots(files)
        order = sorted(
            range(len(adds)), key=lambda i: (adds[i][3] in heavy, -adds[i][4])
        )
        sel = list(order)
        for _ in range(12):
            E2, errs, names = apply(sel)
            if not errs:
                break
            bad_i = culprits(errs, names)
            kinds = sorted(set(re.findall(r"ERROR [^:]*:\d+: ([^:(]*)", errs)))[:3]
            print(f"  {len(sel)} additions: {errs[:80]!r} {kinds}; {len(bad_i)} named")
            if bad_i:
                for i in bad_i:
                    kind, tag, _v, loc, _n = adds[i]
                    refused.add((tag, "*" if kind == "whole" else loc))
                sel = [i for i in sel if i not in bad_i]
                continue
            # the longest prefix that fits; the addition that does not is
            # skipped and the rest tried again (a few times)
            kept_, rest = [], list(sel)
            for _r in range(3):
                lo, hi, best = 0, len(rest) - 1, 0
                while lo <= hi:
                    mid = (lo + hi) // 2
                    if not apply(kept_ + rest[:mid])[1]:
                        best, lo = mid, mid + 1
                    else:
                        hi = mid - 1
                kept_ += rest[:best]
                skipped = rest[best : best + 1]
                for i in skipped:
                    kind, tag, _v, loc, _n = adds[i]
                    refused.add((tag, "*" if kind == "whole" else loc))
                rest = rest[best + 1 :]
                if not rest:
                    break
                if not apply(kept_ + rest)[1]:
                    kept_ += rest
                    rest = []
                    break
            for i in rest:
                kind, tag, _v, loc, _n = adds[i]
                refused.add((tag, "*" if kind == "whole" else loc))
            sel = kept_
        E2, errs, _n = apply(sel)
        print(f"  {len(sel)} of {len(adds)} additions build and fit the .sla")
        left = sorted(set(range(len(adds))) - set(sel))
        if left:
            print(f"  left out: {[adds[i][1] for i in left][:12]}")
        E = E2
        if errs:
            print(errs[:2000])
            break
        ok = exact_count(arch, lid)[1]
        lost = [w for w, a, b in zip(hw_words, base_ok, ok) if a and not b]
        bad = set()
        skipped = 0
        log = {"lost": [], "differ": []}
        if lost:
            now = CT.ctors(lid, arch, lost)
            text = sinc.read_text().splitlines()
            for w, (_txt, ls) in zip(lost, now):
                who = ls[0] if ls else "<none>"
                if ls and ls[0].startswith(sinc.name + ":"):
                    ln = int(ls[0].split(":")[1])
                    mm = re.match(r"^# (\S+): ", text[ln - 2]) if ln >= 2 else None
                    if mm:
                        who = mm.group(1)
                    if mm and "%" in mm.group(1):
                        # a form's copy of an ancestor's copy took the word
                        # from a more specific form: only that constructor
                        # goes
                        BA.SKIP.add(text[ln - 1].split(" { build pred_exec;", 1)[0])
                        skipped += 1
                    elif mm and "@" in mm.group(1):
                        bad.add(mm.group(1))
                if not ls:
                    # nothing decodes the word any more: SLEIGH chose a new
                    # copy by its bits and then found no match in one of the
                    # root's sub-tables, and does not go back.  The copies
                    # added to the form that took the word before are the
                    # suspects.
                    prev = (own.get(w) or "").split("%")[0]
                    for t, k in new_copies:
                        if prev == t or prev.startswith((t + ".", t + "[")):
                            bad.add(f"{t}@{k}")
                log["lost"].append((f"{w:032x}", _txt, who))
            print(
                f"{len(lost)} words lost: {len(bad)} copies removed: {sorted(bad)[:12]}"
            )
        _c, differ = BA.verify_semantics(arch, lid, sinc, words)
        bad |= {t for t in differ if "@" in t and "%" not in t}
        log["differ"] = sorted(differ)
        (BA.config.TMP / f"prefer_hw_sm{arch}_{it}_removed.json").write_text(
            json.dumps(log, indent=1)
        )
        # forms that took a root's body whole: undone where they lost words
        # or act differently
        undo = {
            t
            for t in whole
            if t in differ or any(own0.get(w, "").split("!")[0] == t for w in lost)
        }
        for t in undo:
            ov.pop(t, None)
            refused.add((t, "*"))
            del whole[t]
        if lost and not bad and not undo and not skipped:
            # not attributable: give back everything this round added
            undo = {t for t in whole if t in new_whole}
            for t in undo:
                ov.pop(t, None)
                refused.add((t, "*"))
                del whole[t]
            for base, k in new_copies:
                bad.add(f"{base}@{k}")
        if undo:
            print(
                f"{len(undo)} forms gave back a hand-written body: {sorted(undo)[:12]}"
            )
        if differ:
            print(f"  acting differently: {sorted(differ)[:12]}")
        if bad or undo or skipped:
            for t in bad:
                if "@" not in t:
                    continue
                base, k = _copy_of(t)
                if base not in BA.HWCOPY or int(k) >= len(BA.HWCOPY[base]):
                    continue
                refused.add((base, BA.HWCOPY_LOC[base][int(k)]))
                BA.HWCOPY[base][int(k)] = None
            for base in list(BA.HWCOPY):
                keep = [i for i, c in enumerate(BA.HWCOPY[base]) if c is not None]
                BA.HWCOPY_LOC[base] = [BA.HWCOPY_LOC[base][i] for i in keep]
                BA.HWCOPY[base] = [BA.HWCOPY[base][i] for i in keep]
            E, errs = settle(ov)
            if errs:
                print(errs[:2000])
                break
    # the last removals may themselves cost words (an ancestor's copy takes
    # them back once a form's own copy is gone): copies that hold a word the
    # language decoded exactly before any copy was added are given up
    for _ in range(4):
        ok = exact_count(arch, lid)[1]
        lost = [w for w, a, b in zip(hw_words, base_ok, ok) if a and not b]
        if not lost:
            break
        text = sinc.read_text().splitlines()
        heads, gone = set(), set()
        for _txt, ls in CT.ctors(lid, arch, lost):
            if not ls or not ls[0].startswith(sinc.name + ":"):
                continue
            ln = int(ls[0].split(":")[1])
            mm = re.match(r"^# (\S+): ", text[ln - 2]) if ln >= 2 else None
            if mm and "@" in mm.group(1):
                heads.add(text[ln - 1].split(" { build pred_exec;", 1)[0])
                if "%" not in mm.group(1):
                    gone.add(mm.group(1))
        print(
            f"{len(lost)} words lost after the last round: {len(heads)} copies left out"
        )
        if not heads:
            break
        BA.SKIP.update(heads)
        for t in gone:
            base, k = _copy_of(t)
            if base in BA.HWCOPY_LOC and int(k) < len(BA.HWCOPY_LOC[base]):
                refused.add((base, BA.HWCOPY_LOC[base][int(k)]))
        E, errs = settle(ov)
        if errs:
            print(errs[:2000])
            break
    words = list(BA.INTERCEPT_WORDS[arch])
    BA.verify_semantics(arch, lid, sinc, words)  # the observed words, as built
    return E, ov


def prefer_handwritten_sm100(arch, lid, E, ov, settle, drop_locs, files, covered):
    """The decompiler must not lose what the hand-written grammar gave it.
    Where a generated form with generic semantics takes words that a
    hand-written root renders exactly, the form gets a copy restricted to
    that root's pattern, carrying the root's own body over the root's own
    operand sub-tables (as hidden operands): its text stays the generated
    one, its p-code is the hand-written one.  A root gets a copy only when
    it renders every observed or sampled word of the form it decodes
    exactly.  A copy that costs any observed word its exact rendering, or
    whose p-code differs, is removed."""
    import ctors as CT
    import nv
    import pcode_check as PC
    import transplant as TP

    sinc = L / f"sass_gen_sm{arch}.sinc"
    hw_lang = f"SASS:LE:64:sm_{arch}"
    hw_words = [w for w, _, _ in HW_RES]
    base_ok = exact_count(arch, lid)[1]
    lib = TP.Library(L, files)
    refused: set = set()  # (tag, root) pairs that lost words or failed
    whole: dict = {}  # tag -> root whose body and pattern the form itself took
    own0 = BA.corpus_owners(arch, lid, sinc, hw_words)
    # roots whose operand sub-tables alone would pass the .sla limit
    big = {
        loc
        for loc in heavy_roots(files)
        if (L / loc.split(":")[0])
        .read_text(errors="replace")
        .splitlines()[int(loc.split(":")[1]) - 1]
        .startswith(':"IMAD"^g_imad_mod')
    }
    for it in range(4):
        gen_tags = [t for t in E.tags if t not in ov]
        words = sorted(
            set(BA.INTERCEPT_WORDS[arch])
            | {w for t in gen_tags for w in E.samples.get(t, [])}
        )
        words = sorted(set(words) | _siblings(arch, lid, E, words))
        own = BA.corpus_owners(arch, lid, sinc, words)
        ref = nv.decode_raw(arch, words)
        gp = PC.pcode(lid, arch, words)
        hw = CT.ctors(hw_lang, arch, words)
        by = collections.defaultdict(lambda: collections.defaultdict(list))
        n_hw = 0
        for w, (k, t), (gt, gops), (ht, hl) in zip(words, ref, gp, hw):
            tag = own.get(w)
            if k != "ok" or model.reserved(t) or tag is None or "@" in tag:
                continue
            if not PC.is_generic(gops) or not hl:
                continue
            n = gcheck.norm(t)
            if not (gcheck.norm(gt) == n or gcheck.float_equiv(t, gt)):
                continue
            hx = gcheck.same_meaning(t, ht)
            n_hw += hx
            by[tag][hl[0]].append((w, hx))
        added = 0
        mixed = {}
        new_whole: set = set()
        new_copies: list = []
        specs: list = []  # ("whole"|"copy", tag, value, root) offered this round
        for tag, roots in by.items():
            # one root renders every generic word of the form right: the form
            # itself takes the root's body, its pattern narrowed by the root's
            # (a copy would have the same pattern when the form's lies within
            # the root's, which SLEIGH refuses)
            if (
                len(roots) == 1
                and tag not in whole
                and tag not in ov
                and (tag, "*") not in refused
            ):
                ((loc, rows),) = roots.items()
                c = lib.by_loc.get(loc)
                if c is not None and all(hx for _, hx in rows):
                    pat = re.sub(r"\bpred_exec\s*&\s*", "", " ".join(c.pattern.split()))
                    specs.append(("whole", tag, (c.body, [f"({pat})"]), loc))
                    added += 1
                    continue
            for loc, rows in roots.items():
                xs = [hx for _, hx in rows]
                if not any(xs) or loc in big:
                    continue
                c = lib.by_loc.get(loc)
                if (
                    c is None
                    or (tag, loc) in refused
                    or (tag, loc) in BA.HWCOPY_REFUSED
                ):
                    mixed.setdefault(tag, []).append((loc, sum(xs), len(xs)))
                    continue
                if loc in BA.HWCOPY_LOC.get(tag, []):
                    continue
                # where the root renders only some of the form's words right,
                # the copies are restricted to the values of a group of the
                # form for which it does
                variants = [{}]
                if not all(xs):
                    m = E.models.get(tag)
                    g = _uniform_group(m, rows) if m is not None else None
                    if g is None:
                        mixed.setdefault(tag, []).append((loc, sum(xs), len(xs)))
                        continue
                    bits, good = g
                    variants = [
                        {b: (v >> k) & 1 for k, b in enumerate(bits)} for v in good
                    ]
                pat = re.sub(r"\bpred_exec\s*&\s*", "", " ".join(c.pattern.split()))
                body = c.body.replace("build pred_exec;", "")
                for vb in variants:
                    specs.append(("copy", tag, (f"({pat})", body, vb), loc))
                    added += 1
        print(
            f"generic words the hand-written grammar renders exactly: {n_hw}; "
            f"{added} copies on hand-written roots added; {len(mixed)} forms "
            "with roots that also render some of their words differently"
        )
        (BA.config.TMP / f"prefer_hw_sm{arch}_{it}.json").write_text(
            json.dumps({"mixed": mixed}, indent=1)
        )
        if not added:
            break
        pre_c = {b: list(v) for b, v in BA.HWCOPY.items()}
        pre_l = {b: list(v) for b, v in BA.HWCOPY_LOC.items()}

        def build(chosen):
            BA.HWCOPY.clear()
            BA.HWCOPY.update({b: list(v) for b, v in pre_c.items()})
            BA.HWCOPY_LOC.clear()
            BA.HWCOPY_LOC.update({b: list(v) for b, v in pre_l.items()})
            for kind, tag, val, loc in specs:
                if kind == "whole":
                    ov.pop(tag, None)
                    whole.pop(tag, None)
            new_whole.clear()
            new_copies.clear()
            for kind, tag, val, loc in chosen:
                if kind == "whole":
                    ov[tag] = val
                    whole[tag] = loc
                    new_whole.add(tag)
                else:
                    new_copies.append((tag, len(BA.HWCOPY.get(tag, []))))
                    BA.HWCOPY.setdefault(tag, []).append(val)
                    BA.HWCOPY_LOC.setdefault(tag, []).append(loc)
            E2, errs2 = settle(ov)
            if not errs2 and sla_mib(arch) > LIMIT_MIB:
                errs2 = f"merged .sla {sla_mib(arch):.2f} MiB"
            return E2, errs2

        E, errs = build(specs)
        if errs and "merged .sla" in errs:
            # the copies make the .sla too large to load: keep the subsets that fit
            print(f"{errs} with every copy: keeping the copies that fit")
            accepted: list = []
            pending = [specs]
            while pending:
                part = pending.pop()
                E2, e2 = build(accepted + part)
                if not e2:
                    accepted += part
                elif len(part) > 1:
                    pending += [part[len(part) // 2 :], part[: len(part) // 2]]
                else:
                    kind, tag, _v, loc = part[0]
                    refused.add((tag, "*" if kind == "whole" else loc))
            E, errs = build(accepted)
            print(f"{len(accepted)} of {len(specs)} copies kept within the size limit")
        if errs:
            print(errs[:2000])
            break
        ok = exact_count(arch, lid)[1]
        lost = [w for w, a, b in zip(hw_words, base_ok, ok) if a and not b]
        bad = set()
        if lost:
            now = CT.ctors(lid, arch, lost)
            text = sinc.read_text().splitlines()
            for _txt, ls in now:
                if ls and ls[0].startswith(sinc.name + ":"):
                    ln = int(ls[0].split(":")[1])
                    mm = re.match(r"^# (\S+): ", text[ln - 2]) if ln >= 2 else None
                    if mm and "@" in mm.group(1):
                        bad.add(mm.group(1))
            print(f"{len(lost)} words lost: {len(bad)} copies removed")
        _c, differ = BA.verify_semantics(arch, lid, sinc, words)
        bad |= {t for t in differ if "@" in t}
        # forms that took a root's body whole: undone where they lost words
        # or act differently
        undo = {
            t
            for t in whole
            if t in differ or any(own0.get(w, "").split("!")[0] == t for w in lost)
        }
        for t in undo:
            ov.pop(t, None)
            refused.add((t, "*"))
            del whole[t]
        if lost and not bad and not undo:
            # not attributable: give back everything this round added
            undo = {t for t in whole if t in new_whole}
            for t in undo:
                ov.pop(t, None)
                refused.add((t, "*"))
                del whole[t]
            for base, k in new_copies:
                bad.add(f"{base}@{k}")
        if undo:
            print(f"{len(undo)} forms gave back a hand-written body")
        if bad or undo:
            for t in bad:
                if "@" not in t:
                    continue
                base, k = _copy_of(t)
                if base not in BA.HWCOPY or int(k) >= len(BA.HWCOPY[base]):
                    continue
                refused.add((base, BA.HWCOPY_LOC[base][int(k)]))
                BA.HWCOPY[base][int(k)] = None
            for base in list(BA.HWCOPY):
                keep = [i for i, c in enumerate(BA.HWCOPY[base]) if c is not None]
                BA.HWCOPY_LOC[base] = [BA.HWCOPY_LOC[base][i] for i in keep]
                BA.HWCOPY[base] = [BA.HWCOPY[base][i] for i in keep]
            E, errs = settle(ov)
            if errs:
                print(errs[:2000])
                break
    # every removal above changes what SLEIGH prefers: check again until no
    # observed word has lost its exact rendering
    for _ in range(8):
        ok = exact_count(arch, lid)[1]
        lost = [w for w, a, b in zip(hw_words, base_ok, ok) if a and not b]
        if not lost:
            break
        text = sinc.read_text().splitlines()
        culprits = set()
        for _txt, ls in CT.ctors(lid, arch, lost):
            if ls and ls[0].startswith(sinc.name + ":"):
                ln = int(ls[0].split(":")[1])
                mm = re.match(r"^# (\S+): ", text[ln - 2]) if ln >= 2 else None
                if mm and ("@" in mm.group(1) or mm.group(1).split("!")[0] in whole):
                    culprits.add(mm.group(1).split("!")[0])
        trial = None
        if not culprits:
            # not attributable to one copy: give back every copy and whole
            # body, but only keep that if it brings the words back
            culprits = {f"{b}@{k}" for b, v in BA.HWCOPY.items() for k in range(len(v))}
            culprits |= set(whole)
            trial = copy.deepcopy(
                (BA.HWCOPY, BA.HWCOPY_LOC, BA.HWCOPY_REFUSED, ov, whole)
            )
        print(f"{len(lost)} words lost: {len(culprits)} copies withdrawn")
        for t in culprits:
            if "@" in t:
                b, k = _copy_of(t)
                if b in BA.HWCOPY and int(k) < len(BA.HWCOPY[b]):
                    BA.HWCOPY_REFUSED.add((b, BA.HWCOPY_LOC[b][int(k)]))
                    BA.HWCOPY[b][int(k)] = None
            elif t in whole:
                ov.pop(t, None)
                del whole[t]
        for b in list(BA.HWCOPY):
            keep = [i for i, c in enumerate(BA.HWCOPY[b]) if c is not None]
            BA.HWCOPY_LOC[b] = [BA.HWCOPY_LOC[b][i] for i in keep]
            BA.HWCOPY[b] = [BA.HWCOPY[b][i] for i in keep]
        E, errs = settle(ov)
        if errs:
            raise SystemExit(errs[:2000])
        if trial is not None:
            ok2 = exact_count(arch, lid)[1]
            back = [w for w, a, b in zip(hw_words, base_ok, ok2) if a and not b]
            if len(back) >= len(lost):
                # the copies were not the cause: keep them, accept the loss
                BA.HWCOPY, BA.HWCOPY_LOC, BA.HWCOPY_REFUSED, ov, whole = trial
                E, errs = settle(ov)
                if errs:
                    raise SystemExit(errs[:2000])
                print(
                    f"withdrawing every copy did not bring the {len(lost)} words back: copies kept"
                )
                break
    words = list(BA.INTERCEPT_WORDS[arch])
    BA.verify_semantics(arch, lid, sinc, words)  # the observed words, as built
    return E, ov


REG_NAME = re.compile(r"^-?\|?!?(U?R\d+|U?RZ|U?P\d|U?PT|CC|B\d+)\|?(\.reuse)?$")


def _word_variants(
    m, rows, cw, limit: int = 16, mods_only: bool = False
) -> list:  # noqa: C901
    """Bit constraints, one per combination of m's enumerated group values
    among the compiled-code words of rows [(word, exact)] the root renders
    exactly, leaving out any combination a word it renders wrongly shares.

    Only the modifier groups count, not the register fields: a copy pinned
    to one word's registers covers that word alone (ISETP's 107 copies of
    one form on sm_80, none of them taking compiled code's other words).
    mods_only (sm_5x/6x, where compiled code is scarce): every word of rows
    counts, not only compiled code's."""
    groups = [
        g
        for g in m.groups
        if g.numeric is None
        and not getattr(g, "literal", False)
        and g.bits
        and g.values
        and not all(
            REG_NAME.match(seg.strip())
            for segs in g.values.values()
            for seg in segs
            if seg.strip()
        )
    ]
    if mods_only:
        # compiled code's combinations first
        rows = sorted(rows, key=lambda r: r[0] not in cw)
        cw = {w for w, _ in rows}
        limit = 3 * limit

    def combo(w):
        return tuple((b, (w >> b) & 1) for g in groups for b in g.bits)

    bad = {combo(w) for w, hx in rows if not hx}
    out = []
    for w, hx in rows:
        if not hx or w not in cw:
            continue
        c = combo(w)
        if c in bad or dict(c) in out:
            continue
        out.append(dict(c))
    return out[:limit]


def _siblings(arch, lid, E, words, cap=32) -> set:
    """For each form still generic on `words`, its first word with each value
    of each enumerated group set: a form spanning several hand-written roots
    (MUFU's function, one root per value) shows them all, so its copies
    can follow the roots instead of one root's body taking the whole form."""
    import pcode_check as PC

    sinc = L / f"sass_gen_sm{arch}.sinc"
    own = BA.corpus_owners(arch, lid, sinc, words)
    first: dict = {}
    for w, (_t, ops) in zip(words, PC.pcode(lid, arch, words)):
        tag = (own.get(w) or "").split("%")[0]
        if tag and "@" not in tag and PC.is_generic(ops):
            first.setdefault(tag, w)
    out: set = set()
    for tag, w0 in first.items():
        m = E.models.get(tag)
        if m is None:
            continue
        n = 0
        for g in m.groups:
            if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
                continue
            if not g.values or len(g.values) > 16:
                continue
            for v in g.values:
                w = w0
                for k, b in enumerate(g.bits):
                    w = (w & ~(1 << b)) | (((v >> k) & 1) << b)
                out.add(w)
                n += 1
            if n >= cap:
                break
    return out - set(words)


def _uniform_group(m, rows):
    """(bits, values) of the enumerated group of m, with the fewest values,
    each of whose values the root renders either always or never exactly on
    rows [(word, exact)]; values only the root renders right."""
    best = None
    for g in m.groups:
        if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
            continue
        if not g.values or len(g.values) > 64:
            continue
        by: dict = {}
        for w, hx in rows:
            by.setdefault(model.group_value(w, g.bits), set()).add(hx)
        if len(by) > 16:
            # a register number: each value seen on a word or two is trivially
            # uniform, and a copy per value costs the .sla more than it fixes
            continue
        if len(by) > 1 and all(len(x) == 1 for x in by.values()):
            good = sorted(v for v, x in by.items() if True in x)
            if good and (best is None or len(by) < best[2]):
                best = (list(g.bits), good, len(by))
    return (best[0], best[1]) if best else None


def semantics_round(arch: int, lid: str, E):
    """Choose bodies once, sampling every observed word a form decodes;
    only the forms that decode compiled code count for splitting unless
    SPLIT_ALL is set."""
    sinc = L / f"sass_gen_sm{arch}.sinc"
    cw = BA.corpus_words(arch)
    own = BA.corpus_owners(arch, lid, sinc, BA.INTERCEPT_WORDS[arch])
    real = {own[w] for w in cw if w in own}
    print(
        f"{sum(w in own for w in cw)} of {len(cw)} corpus words owned by "
        "generated constructors"
    )
    BA.SPLIT_BEFORE.clear()
    BA.SPLIT_BEFORE.update(BA.SPLIT)
    return BA.choose_semantics(arch, E, own, real)


def check_semantics(arch: int, lid: str, E, ov: dict, settle):
    """Compare each generated form's p-code with the hand-written grammar's
    on every observed word both render exactly; a form that acts
    differently on any of them gets the next hand-written body on offer, or
    generic semantics."""
    sinc = L / f"sass_gen_sm{arch}.sinc"
    rounds = 8
    hw_words = [w for w, _, _ in HW_RES]
    base_ok = exact_count(arch, lid)[1]
    owner0 = BA.corpus_owners(arch, lid, sinc, hw_words)

    def keep_text(E, ov):
        """A body that reads hand-written sub-tables adds them to the pattern;
        where one of them does not match a word the form decoded before, the
        word is lost: such forms go back to generic semantics."""
        for _ in range(3):
            ok = exact_count(arch, lid)[1]
            lost = {
                owner0.get(w) for w, a, b in zip(hw_words, base_ok, ok) if a and not b
            } - {None}
            if not lost:
                break
            # the form, or the forms it was split into since
            lost = {
                x for x in E.tags if any(x == t or x.startswith(t + "[") for t in lost)
            } | lost
            print(f"{len(lost)} forms lost words with their new bodies: generic")
            BA.GENERIC.update(lost)
            for t in lost:
                ov.pop(t, None)
            E, errs = settle(ov)
        return E, ov

    for it in range(rounds):
        words = (
            list(BA.INTERCEPT_WORDS[arch])
            + [w for t in E.tags for w in E.samples.get(t, [])]
            + BA.sem_words(arch)
        )
        checked, bad = BA.verify_semantics(arch, lid, sinc, words)
        if not bad:
            break
        nsplit = 0
        for t in bad:
            m = E.models.get(t)
            # a body right for some values of a group and wrong for others:
            # one form per value, each checked on its own
            if (
                BA.SPLIT_ALL[0]
                and t not in BA.SPLIT
                and m is not None
                and it < rounds - 2
            ):
                ws_, oks = zip(*checked[t])
                bits = BA._splitting_group(m, list(ws_), list(oks))
                if bits is not None:
                    BA.SPLIT[t] = bits
                    nsplit += 1
                    continue
            if it < rounds - 2 and split_by_mode(E, t, checked, rounding_only=True):
                # right in some rounding modes (a template that rounds .RP
                # where the hand-written body does not): those modes keep it
                nsplit += 1
            elif t in ov and BA.CHOICE.get(t, 0) + 1 < BA.MAX_CHOICES:
                BA.CHOICE[t] = BA.CHOICE.get(t, 0) + 1
            elif it < rounds - 2 and split_by_mode(E, t, checked, bare_only=True):
                # out of bodies: a mode group (MUFU's function, VOTE's mode)
                # may decide which hand-written body is right
                nsplit += 1
            else:
                BA.GENERIC.add(t)
        if nsplit:
            print(f"{nsplit} forms split where the p-code differs for some values")
        if it >= rounds - 2:
            # last rounds: whatever still differs keeps generic semantics
            BA.GENERIC.update(bad)
            for t in bad:
                ov.pop(t, None)
            E, errs = settle(ov)
            if errs:
                print(errs[:2000])
                break
            E, ov = keep_text(E, ov)
            continue
        ov = semantics_round(arch, lid, E)
        ov = {t: b for t, b in ov.items() if t not in BA.GENERIC}
        E, errs = settle(ov)
        if errs:
            print(errs[:2000])
            break
        E, ov = keep_text(E, ov)
    words = list(BA.INTERCEPT_WORDS[arch])
    BA.verify_semantics(arch, lid, sinc, words)  # the observed words, as built
    (BA.config.TMP / f"semantics_sm{arch}.json").write_text(
        json.dumps(
            {
                t: {
                    "why": BA.REASON.get(t, ("",))[0],
                    "detail": repr(BA.REASON.get(t, ("", None))[1])[:500],
                    "generic": t in BA.GENERIC,
                    "body": t in ov,
                }
                for t in E.tags
            },
            indent=1,
        )
    )
    return E, ov


def exact_count(arch: int, lid: str) -> tuple[int, list]:
    import ctors as CT

    words = [w for w, _, _ in HW_RES]
    got = CT.ctors(lid, arch, words)
    ok = []
    for (w, _, (k, t)), (txt, _locs) in zip(HW_RES, got):
        # a drawn word never makes a change cost or earn anything
        ok.append(
            w in DRAWN
            or k == "ok"
            and not model.reserved(t)
            and (gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt))
        )
    return sum(ok), ok


def restore_roots(arch, lid, drop_locs, files, covered, E, write_and_compile):
    """Put back replaced hand-written roots that decoded a word exactly which
    the merged language now gets wrong, when that does not lower the number
    of observed words decoded exactly."""
    base, ok = exact_count(arch, lid)
    cand = set()
    for (w, (htxt, locs), (k, t)), good in zip(HW_RES, ok):
        if (
            good
            or k != "ok"
            or model.reserved(t)
            or not locs
            or locs[0] not in drop_locs
        ):
            continue
        if w in DRAWN:
            continue
        if gcheck.norm(htxt) == gcheck.norm(t) or gcheck.float_equiv(t, htxt):
            cand.add(locs[0])
    if not cand:
        return drop_locs

    def trial(locs):
        for f in files:
            strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs - locs)
        errs = write_and_compile(E)
        if errs or sla_mib(arch) > LIMIT_MIB:
            return -1
        return exact_count(arch, lid)[0]

    kept = set()
    if trial(cand) > base:
        kept = set(cand)
    else:
        for loc in sorted(cand)[:12]:
            n = trial(kept | {loc})
            if n > base:
                kept.add(loc)
                base = n
    for f in files:
        strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs - kept)
    write_and_compile(E)
    print(f"restored {len(kept)} of {len(cand)} replaced hand-written roots")
    return drop_locs - kept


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
        if BA.config.wanted(r)
    ]
    rows = gcheck.check(lid, arch, words)
    c = collections.Counter(r[3] for r in rows)
    print(f"sm_{arch} merged: {dict(c)}  exact {100*c['exact']/max(1, len(rows)):.2f}%")
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(BA.config.WORK / f"check_merged_sm{arch}.json", "w"),
    )
    # why each generated form has the semantics it has (private report)
    json.dump(
        {t: [k, repr(d)[:300]] for t, (k, d) in BA.REASON.items()},
        open(BA.config.WORK / f"semantics_sm{arch}.json", "w"),
        indent=0,
    )


if __name__ == "__main__":

    if os.environ.get("PYTHONHASHSEED") != "0":
        # set and dict-of-set iteration over strings follows the per-process
        # hash salt; fix it so two builds from the same inputs agree
        os.environ["PYTHONHASHSEED"] = "0"
        os.execv(sys.executable, [sys.executable] + sys.argv)
    if os.environ.get("PROBE_TIMES"):
        # the clock at the end of each line: where a long build spends its time
        import builtins
        import time

        _print = builtins.print

        def _timed(*a, **k):
            if k.get("file") not in (None, sys.stdout):
                return _print(*a, **k)
            _print(*a, f"[{time.strftime('%H:%M:%S')}]", **k)

        builtins.print = _timed
    main(int(sys.argv[1]))
