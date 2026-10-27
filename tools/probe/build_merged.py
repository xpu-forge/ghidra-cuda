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


def form_ops(E: emit.Emitter, arch: int = 80) -> set[int]:
    ops = set()
    for t, ws in E.samples.items():
        for w in ws:
            ops.add(w & 0xFFF if arch >= 70 else (w >> 48) & 0xFFFF)
    return ops


LIMIT_MIB = 15.5  # Ghidra cannot load a .sla that inflates past 16 MiB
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
    )
    hw = CT.ctors(f"SASS:LE:64:sm_{arch}", arch, words)
    ref = nv.decode_raw(arch, words)
    HW_RES[:] = list(zip(words, hw, ref))
    gen = [g for g in __import__("ghd").disasm(glid, arch, words)]
    ok_by_loc = collections.defaultdict(
        lambda: [0, 0, 0, 0]
    )  # words, generated exact, hand-written exact, decoded only by hand-written
    for (htxt, locs), (k, t), g in zip(hw, ref, gen):
        # reserved encodings nvdisasm prints as INVALIDn (12.6) or ???n (12.9) are not scored
        if not locs or k != "ok" or model.reserved(t):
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
    # its words exactly and leaves none of them undecoded; a root that renders
    # every one of its words exactly is kept unless the generated layer does
    # better, since its p-code is written by hand
    drop = {
        loc
        for loc, (n, ge, he, lost) in ok_by_loc.items()
        if n and (ge > he or (ge == he and he < n)) and not lost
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
    )
    E, errs = BA.resolve_clashes(
        arch, load(), None, gen_only, f"sass_gen_sm{arch}.slaspec"
    )
    if errs:
        raise SystemExit(errs[:2000])
    covered = set() if "--keep-all" in sys.argv else form_ops(E, arch)
    drop_locs = droppable_roots(arch, E) if "--by-words" in sys.argv else None
    if drop_locs is not None and arch >= 100:
        # the generic hand-written IMAD root costs ~14.5 MiB of .sla on its own;
        # on Blackwell the generated IMAD forms replace it outright so the
        # language fits the 16 MiB limit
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
            E, errs = BA.resolve_clashes(arch, load(), ov, write_and_compile)
        return E, errs

    ov = {}
    E, errs = settle(ov)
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
    if sla_mib(arch) > LIMIT_MIB:
        print(f"merged .sla {sla_mib(arch):.2f} MiB is still over {LIMIT_MIB} MiB")
    if "--transplant" in sys.argv:
        E, ov = check_semantics(arch, lid, E, ov, settle)
        if drop_locs is not None:
            E = prefer_hand_written(
                arch, lid, E, ov, settle, drop_locs, files, covered, write_and_compile
            )
    _score(lid, arch, ov)


def prefer_hand_written(
    arch, lid, E, ov, settle, drop_locs, files, covered, write_and_compile
):
    """Observed words the hand-written grammar renders exactly with a real
    body but the merged grammar decodes with a generic one go back to the
    hand-written constructor: a generated form all of whose exactly rendered
    observed words the hand-written grammar also renders exactly is left out
    and the roots that decode those words are kept.  A change that loses
    any exactly rendered word is undone."""
    import ctors as CT
    import pcode_check as PC

    sinc = L / f"sass_gen_sm{arch}.sinc"
    words = [w for w, _, _ in HW_RES]

    def right(txt, t):
        return gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt)

    tried: set = set()
    for rnd in range(4):
        _n0, ok0 = exact_count(arch, lid)
        own = CT.ctors(lid, arch, words)
        gp = PC.pcode(lid, arch, words)
        hp = PC.pcode(f"SASS:LE:64:sm_{arch}", arch, words)
        tag_at = {}
        for i, ln in enumerate(sinc.read_text().splitlines(), 1):
            mm = re.match(r"^# (\S+): ", ln)
            if mm:
                tag_at[i + 1] = mm.group(1).split("!")[0]
        want = collections.defaultdict(set)  # form -> roots of its words
        only_gen = collections.Counter()  # form -> words only it renders exactly
        owned = collections.defaultdict(list)  # form -> word indices
        generic_left = 0
        for i, (
            (w, (htxt, hlocs), (k, t)),
            ok,
            (_mt, mlocs),
            (_g, gops),
            (_h, hops),
        ) in enumerate(zip(HW_RES, ok0, own, gp, hp)):
            if k != "ok" or model.reserved(t) or not mlocs:
                continue
            if not mlocs[0].startswith(sinc.name + ":"):
                continue
            tag = tag_at.get(int(mlocs[0].split(":")[1]))
            if tag is None:
                continue
            owned[tag].append(i)
            hexact = right(htxt, t)
            if ok and not hexact:
                only_gen[tag] += 1
            if (
                ok
                and hexact
                and hlocs
                and PC.is_generic(gops)
                and not PC.is_generic(hops)
            ):
                want[tag].add(hlocs[0])
                generic_left += 1
        cand = {g for g in want if not only_gen[g] and g not in tried}
        print(
            f"hand-written semantics: {generic_left} exactly rendered words have a "
            f"generic body; {len(cand)} forms to leave out"
        )
        if not cand:
            break
        tried |= cand

        def apply(skip_tags, keep_roots):
            BA.SKIP.clear()
            BA.SKIP.update(base_skip | skip_tags)
            BA.SKIP.update(f"{g}!{k}" for g in skip_tags for k in range(12))
            drop_locs.clear()
            # the heavy IMAD roots stay out: they alone would pass the .sla limit
            drop_locs.update(base_drop - (keep_roots - heavy))
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
            E2, errs = settle(ov)
            if not errs and sla_mib(arch) > LIMIT_MIB:
                errs = f"merged .sla {sla_mib(arch):.2f} MiB"
            return E2, errs

        base_skip, base_drop = set(BA.SKIP), set(drop_locs)
        heavy = {
            loc
            for loc in heavy_roots(files)
            if (L / loc.split(":")[0])
            .read_text(errors="replace")
            .splitlines()[int(loc.split(":")[1]) - 1]
            .startswith(':"IMAD"^g_imad_mod')
        }
        accepted: set = set()
        pending = [sorted(cand)]
        while pending:
            part = set(pending.pop())
            trial = accepted | part
            E2, errs = apply(trial, set().union(set(), *(want[g] for g in trial)))
            lost = []
            if not errs:
                ok1 = exact_count(arch, lid)[1]
                lost = [i for i, (x, y) in enumerate(zip(ok0, ok1)) if x and not y]
            if not errs and not lost:
                accepted = trial
                E = E2
            elif len(part) > 1:
                part = sorted(part)
                pending += [part[: len(part) // 2], part[len(part) // 2 :]]
        E, errs = apply(accepted, set().union(set(), *(want[g] for g in accepted)))
        if errs:
            raise SystemExit(errs[:2000])
        print(f"  {len(accepted)} of {len(cand)} forms left out without losing a word")
    return E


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
        words = list(BA.INTERCEPT_WORDS[arch]) + [
            w for t in E.tags for w in E.samples.get(t, [])
        ]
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
                and not m.children
                and it < rounds - 2
            ):
                ws_, oks = zip(*checked[t])
                bits = BA._splitting_group(m, list(ws_), list(oks))
                if bits is not None:
                    BA.SPLIT[t] = bits
                    nsplit += 1
                    continue
            if t in ov and BA.CHOICE.get(t, 0) + 1 < BA.MAX_CHOICES:
                BA.CHOICE[t] = BA.CHOICE.get(t, 0) + 1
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
        ok.append(
            k == "ok"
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


if __name__ == "__main__":
    main(int(sys.argv[1]))
