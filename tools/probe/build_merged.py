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


HW[50] = HW[52] = HW[60]  # Maxwell: Pascal's hand-written grammar


def wrap(arch: int, body: str, base: str) -> str:
    """The language files put every 64-bit constructor but the control
    word's in `with : cslot=0` (see sass_pascal_base.sinc).  The build's own
    languages leave it out: cslot is 0 for every word they score, and a
    context constraint changes how `sleigh -l` prints the patterns whose
    conflicts the build resolves."""
    return base + body


def form_ops(E: emit.Emitter, arch: int = 80) -> set[int]:
    ops = set()
    for t, ws in E.samples.items():
        for w in ws:
            ops.add(w & 0xFFF if arch >= 70 else (w >> 48) & 0xFFFF)
    return ops


drop_locs_observed: list = []
GEN_EXACT: dict = {}
GEN_NONE: dict = {}  # observed word -> the generated layer alone decodes it to nothing
WORDS: list = []
LIMIT_MIB = 15.5  # Ghidra cannot load a .sla that inflates past 16 MiB


def sla_mib(arch: int) -> float:
    import zlib

    d = (L / f"sass_merged_sm{arch}.sla").read_bytes()
    return len(zlib.decompress(d[d.index(b"x") :])) / 2**20


def same_mnemonic(txt: str, ref: str) -> bool:
    """A decode that names the instruction nvdisasm names, modifiers
    included (operands may differ): worth keeping over no decode at all."""
    if not txt or txt.startswith("<none>"):
        return False
    a, b = (model.strip_guard(x).split() for x in (txt, ref))
    return bool(a and b) and a[0] == b[0]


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
    rescued = collections.Counter()
    for w, (txt, locs), (k, t) in zip(words, got, ref):
        if not locs or k != "ok" or not locs[0].startswith(f"m{arch}_"):
            continue
        loc = locs[0][len(f"m{arch}_") :]
        ok = gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt)
        if ok and not GEN_EXACT.get(w):
            right[loc] += 1  # only this root renders it right
        elif not ok and GEN_EXACT.get(w):
            stolen[loc] += 1
        if not ok and GEN_NONE.get(w) and same_mnemonic(txt, t):
            rescued[loc] += 1  # the only decoder of this word
    # a root that is the only right rendering, or the only decoder, of some
    # word stays; pattern conflicts with it are resolved by specialising the
    # generated side
    return {
        loc for loc, n in stolen.items() if n and not right[loc] and not rescued[loc]
    }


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
    for _ in range(8):
        # the compiler can name identical pairs the conflict report did not
        if "identical patterns" not in errs or not E.drop_identical(
            errs, f"sass_gen_sm{arch}.sinc"
        ):
            break
        rewrite()
        errs = BA.compile_lang(arch)
    if errs:
        raise SystemExit(errs[:2000])
    glid = BA.register_language(arch)
    recs = [json.loads(ln) for ln in open(BA.config.SEEDS / f"sm_{arch}.jsonl")]
    words = sorted(
        {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        | set(BA.corpus_words(arch))
    )
    hw = CT.ctors(BA.hw_language(arch), arch, words)
    ref = nv.decode_raw(arch, words)
    gen = [g for g in __import__("ghd").disasm(glid, arch, words)]
    ok_by_loc = collections.defaultdict(
        lambda: [0, 0, 0, 0]
    )  # words, generated exact, hand-written exact, decoded only by hand-written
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
        ok_by_loc[locs[0]][3] += g.startswith("<none>") and same_mnemonic(htxt, t)
    # replace a root only where the generated layer renders at least as many of
    # its words exactly and leaves none of them undecoded
    drop = {
        loc
        for loc, (n, ge, he, lost) in ok_by_loc.items()
        if n and ge >= he and not lost
    }
    GEN_EXACT.clear()
    GEN_NONE.clear()
    for w, (k, t), g in zip(words, ref, gen):
        g = g.split("\u0001")[0]
        GEN_EXACT[w] = (
            k == "ok"
            and not g.startswith("<none>")
            and (gcheck.norm(g) == gcheck.norm(t) or gcheck.float_equiv(t, g))
        )
        GEN_NONE[w] = k == "ok" and g.startswith("<none>")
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
                wrap(
                    arch,
                    "".join(f'@include "{x}"\n' for x in inc[1:])
                    + f'@include "sass_gen_sm{arch}.sinc"\n',
                    f'@include "{inc[0]}"\n',
                )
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

    def settle(ov):
        """Emit and compile; bodies that do not compile fall back to the
        generic semantics."""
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
                head = re.match(r"^(\w+):", text[ln - 1]) if ln <= len(text) else None
                if head and head.group(1) in BA.CLONES:
                    # a copied hand-written sub-table that does not compile
                    # here: the bodies that read it go generic
                    name = head.group(1)
                    BA.CLONES.pop(name)
                    for t, (_b, extra) in ov.items():
                        if name in extra:
                            drop.add(t)
                            BA.FORCE_GENERIC.add(t)
                    continue
                for k in range(ln - 1, max(ln - 6, 0), -1):
                    mm = re.match(r"^# (\S+): ", text[k - 1])
                    if mm:
                        drop.add(mm.group(1))
                        break
            copies = {t for t in drop if "!hw" in t}
            for t in copies:
                # a root-restricted copy that does not compile: left out
                base, k = t.split("!hw", 1)
                BA.COPY_BAD.add((base, BA.COPY_LOC.get((base, int(k)))))
                lst = BA.COPIES.get(base, [])
                if int(k) < len(lst):
                    lst[int(k)] = None
            drop &= set(ov)
            if not drop and not copies:
                break
            (BA.config.TMP / f"settle_errs_sm{arch}.txt").open("a").write(
                errs + "\n----\n"
            )
            print(
                f"falling back to generic semantics for {len(drop)} constructors"
                f" (first error: {errs.splitlines()[0][:200]})"
            )
            for t in drop:
                ov.pop(t)
                BA.WHY[t] = "copied body does not compile"
                # try again reading the hand-written operand tables (their
                # widths), next round; a copy that does not compile either
                # stays generic
                (BA.FORCE_GENERIC if t in BA.MODE_B else BA.MODE_B).add(t)
            E = BA.emit_arch(arch, load(), ov)
            errs = write_and_compile(E)
        return E, errs

    ov = {}
    errs = write_and_compile(E)
    if "--transplant" in sys.argv and not errs:
        BA.HW_FILES[arch] = files
        _register(lid, arch)
        cw = BA.corpus_words(arch)
        sinc = L / f"sass_gen_sm{arch}.sinc"
        for _ in range(8):
            # every observed word votes, not only each form's samples
            own = BA.corpus_owners(arch, lid, sinc, BA.observed_words(arch))
            print(
                f"{len(own)} of {len(cw)} corpus words owned by generated constructors"
            )
            before, mb = dict(BA.SPLIT), set(BA.MODE_B)
            ov = BA.choose_semantics(arch, E, own)
            E, errs = settle(ov)
            if not errs and sla_mib(arch) > LIMIT_MIB:
                print(
                    f"splitting {len(BA.SPLIT) - len(before)} forms makes the .sla "
                    f"{sla_mib(arch):.2f} MiB: not split"
                )
                BA.SPLIT.clear()
                BA.SPLIT.update(before)
                E, errs = settle(ov)
                break
            if errs:
                break
            _register(lid, arch)
            # a body that runs differently from the hand-written grammar's on a
            # word both render right is copied again reading the hand-written
            # operand tables; failing that it is replaced by the generic one
            bad = BA.check_semantics(arch, lid, E, sinc)
            for t in bad:
                if "!hw" in t:
                    base, k = t.split("!hw", 1)
                    BA.COPY_BAD.add((base, BA.COPY_LOC.get((base, int(k)))))
                    continue
                BA.WHY[t] = "ran differently from the hand-written grammar"
                if t in ov and t not in BA.MODE_B:
                    BA.MODE_B.add(t)
                else:
                    BA.FORCE_GENERIC.add(t)
                ov.pop(t, None)
            if bad:
                E, errs = settle(ov)
            # split forms and re-copied bodies get their semantics next round
            if errs or (BA.SPLIT == before and BA.MODE_B == mb and not bad):
                break
        for _ in range(3):
            if errs:
                break
            _register(lid, arch)
            bad = BA.check_semantics(arch, lid, E, sinc)
            if not bad:
                break
            for t in bad:
                if "!hw" in t:
                    base, k = t.split("!hw", 1)
                    BA.COPY_BAD.add((base, BA.COPY_LOC.get((base, int(k)))))
                    lst = BA.COPIES.get(base, [])
                    if int(k) < len(lst):
                        lst[int(k)] = None
                    continue
                BA.WHY[t] = "ran differently from the hand-written grammar"
                BA.FORCE_GENERIC.add(t)
                ov.pop(t, None)
            E, errs = settle(ov)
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
    BA.resolve_conflicts(
        E,
        arch,
        spec.name,
        lambda: write_and_compile(E),
        budget=lambda: sla_mib(arch) <= LIMIT_MIB,
    )
    errs = write_and_compile(E)
    if errs:
        print(errs[:2000])
        return
    if "--transplant" in sys.argv and drop_locs is not None:
        E = prefer_hand_written(
            arch, lid, E, ov, settle, drop_locs, files, covered, write_and_compile
        )
    if drop_locs is not None and drop_shadowed_roots(arch, lid, files):
        errs = write_and_compile(E)
        if errs:
            print(errs[:2000])
            return
    if "--transplant" in sys.argv:
        # the passes after the semantics rounds move words between forms
        # (conflict ordering, forms left out): check every body once more
        # random words of the probed forms are checked too: a form whose body
        # is right for some values of a modifier group is split by it once,
        # whatever still differs keeps generic semantics, and a build that
        # still has a body acting differently is refused
        sinc = L / f"sass_gen_sm{arch}.sinc"
        split_done: set = set()
        for it in range(6):
            bad = BA.check_semantics(arch, lid, E, sinc)
            if not bad:
                break
            nsplit = 0
            for t in sorted(bad) if it < 3 else ():
                m = E.model_of.get(t)
                if m is None or t in BA.SPLIT or t in split_done or "!hw" in t:
                    continue
                bits = BA.outcome_group(m, BA.CHECKED.get(t, []))
                if bits is not None:
                    BA.SPLIT[t] = bits
                    split_done.add(t)
                    nsplit += 1
            print(
                f"{len(bad)} forms act differently: {nsplit} split by a group, the rest generic"
            )
            for t in bad:
                if t in split_done and nsplit:
                    continue
                if "!hw" in t:
                    base, k = t.split("!hw", 1)
                    lst = BA.COPIES.get(base, [])
                    if int(k) < len(lst):
                        lst[int(k)] = None
                    continue
                BA.FORCE_GENERIC.add(t)
                ov.pop(t, None)
            E, errs = settle(ov)
            if not errs:
                BA.resolve_conflicts(
                    E,
                    arch,
                    spec.name,
                    lambda: write_and_compile(E),
                    budget=lambda: sla_mib(arch) <= LIMIT_MIB,
                )
                errs = write_and_compile(E)
            if errs:
                print(errs[:2000])
                return
        else:
            raise SystemExit("forms still act differently after the last round")
    _score(lid, arch, ov)
    json.dump(BA.WHY, open(BA.config.TMP / f"semantics_sm{arch}.json", "w"), indent=0)


def drop_shadowed_roots(arch: int, lid: str, files: list[str]) -> int:
    """A kept hand-written root whose own canonical word (the one the repo's
    synthetic-grammar test builds for it) the merged language decodes with a
    generated form exactly as nvdisasm prints it, and that decodes no
    observed word itself, is a stale encoding: it is replaced too.
    Returns how many roots were replaced (the merged language must then be
    written and compiled again)."""
    import ctors as CT
    import nv

    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests" / "synth"))
    import generate_synth_cubin as GS

    marked = {f"m{arch}_{f}" for f in files}
    spec = L / f"sass_merged_sm{arch}.slaspec"
    roots = [c for c in GS.parse_slaspec(spec) if c.source.split(":")[0] in marked]
    synth = GS.synth_pascal if arch < 70 else GS.synth_volta
    words = [int.from_bytes(synth(c), "little") for c in roots]
    got = CT.ctors(lid, arch, words)
    ref = nv.decode_raw(arch, words)
    owners = {
        locs[0] for _t, locs in CT.ctors(lid, arch, BA.observed_words(arch)) if locs
    }
    n = 0
    for c, (txt, locs), (k, t) in zip(roots, got, ref):
        if not locs or locs[0] == c.source or c.source in owners or k != "ok":
            continue
        if gcheck.norm(txt) != gcheck.norm(t) and not gcheck.float_equiv(t, txt):
            continue
        f, ln = c.source.split(":")
        lines = (L / f).read_text().splitlines()
        i = int(ln) - 1
        while i < len(lines) and not lines[i].startswith(":"):
            i += 1  # the reported line can sit just above the header
        depth, seen = 0, False
        while i < len(lines):
            code = re.sub(r"#.*$", "", lines[i])
            depth += code.count("{") - code.count("}")
            seen = seen or "{" in code
            lines[i] = "#GEN# " + lines[i]
            i += 1
            if seen and depth == 0:
                break
        (L / f).write_text("\n".join(lines) + "\n")
        n += 1
    print(f"{n} kept hand-written roots shadowed on their own canonical word: replaced")
    return n


def prefer_hand_written(
    arch, lid, E, ov, settle, drop_locs, files, covered, write_and_compile
):
    """Observed words the hand-written grammar renders exactly with a real
    body but the merged grammar decodes with a generic one go back to the
    hand-written root: a generated form none of whose exactly rendered words
    only it renders exactly is left out, and the roots of those words are
    kept.  Forms are tried in halves; a set that loses an exactly rendered
    observed word, or breaks the .sla budget, is undone."""
    import ctors as CT
    import nv

    sinc = L / f"sass_gen_sm{arch}.sinc"
    words = BA.observed_words(arch)
    ref = nv.decode_raw(arch, words)

    def right(txt, t):
        return not txt.startswith("<none>") and (
            gcheck.norm(txt) == gcheck.norm(t) or gcheck.float_equiv(t, txt)
        )

    def exact():
        return [
            k == "ok" and right(txt, t)
            for (k, t), (txt, _l) in zip(ref, CT.ctors(lid, arch, words))
        ]

    generic = re.compile(r"CALLOTHER sass_\w+")
    import transplant as TP

    lib = TP.Library(L, files, BA.HW_BASE.get(arch))
    main = "instr128" if arch >= 70 else "instr64"
    hw = CT.pcode(BA.hw_language(arch), arch, words)
    tried: set = set()
    for _ in range(3):
        ok0 = exact()
        got = CT.pcode(lid, arch, words)
        tag_at = {}
        for i, ln in enumerate(sinc.read_text().splitlines(), 1):
            mm = re.match(r"^# (\S+): ", ln)
            if mm:
                tag_at[i + 1] = mm.group(1).split("!")[0]
        want = collections.defaultdict(set)  # form -> roots of its words
        only_gen = collections.Counter()  # form -> words only it renders exactly
        left = 0
        for (k, t), ok, (gt, gl, _f, gp), (ht, hl, _g, hp) in zip(ref, ok0, got, hw):
            if k != "ok" or not gl.startswith(sinc.name + ":"):
                continue
            tag = tag_at.get(int(gl.split(":")[1]))
            if tag is None:
                continue
            hexact = right(ht, t)
            if ok and not hexact:
                only_gen[tag] += 1
            if ok and hexact and hl and generic.search(gp) and not generic.search(hp):
                want[tag].add(hl)
                left += 1
        base_skip, base_drop = set(BA.SKIP), set(drop_locs)

        def apply(tags):
            BA.SKIP.clear()
            BA.SKIP.update(base_skip | tags)
            drop_locs.clear()
            drop_locs.update(base_drop - set().union(set(), *(want[g] for g in tags)))
            for f in files:
                strip_roots(L / f, L / f"m{arch}_{f}", covered, drop_locs)
            E2, errs = settle(ov)
            if not errs:
                BA.resolve_conflicts(
                    E2,
                    arch,
                    f"sass_merged_sm{arch}.slaspec",
                    lambda: write_and_compile(E2),
                    budget=lambda: sla_mib(arch) <= LIMIT_MIB,
                )
                errs = write_and_compile(E2)
            if not errs and sla_mib(arch) > LIMIT_MIB:
                errs = f"merged .sla {sla_mib(arch):.2f} MiB"
            return E2, errs

        # first: a copy of the form restricted to each such root, for the
        # forms that own these words now (ownership moved since the rounds)
        added, new = 0, []
        for tag, roots in want.items():
            have = {
                BA.COPY_LOC.get((tag, k)) for k in range(len(BA.COPIES.get(tag, [])))
            }
            for loc in sorted(roots - have):
                if (tag, loc) in BA.COPY_BAD:
                    continue
                r = lib.copy_root(loc, main, "p")
                if r is None:
                    continue
                BA.ALIASES.update(r[3])
                BA.CLONES.update(r[4])
                BA.COPIES.setdefault(tag, []).append((r[0], r[1]))
                BA.COPY_LOC[(tag, len(BA.COPIES[tag]) - 1)] = loc
                new.append((tag, len(BA.COPIES[tag]) - 1))
                added += 1
        if added:
            E2, errs = apply(set())
            if not errs and not any(x and not y for x, y in zip(ok0, exact())):
                E = E2
                print(
                    f"  {added} root-restricted copies for the forms that own them now"
                )
                continue
            for tag, k in new:  # undo
                BA.COPIES[tag][k] = None
                BA.COPY_BAD.add((tag, BA.COPY_LOC[(tag, k)]))
        cand = sorted(g for g in want if not only_gen[g] and g not in tried)
        print(
            f"hand-written semantics: {left} exactly rendered words have a generic"
            f" body; {len(cand)} forms to leave out"
        )
        if not cand:
            break
        tried |= set(cand)
        accepted: set = set()
        pending = [cand]
        while pending:
            part = set(pending.pop())
            E2, errs = apply(accepted | part)
            lost = True
            if not errs:
                lost = any(x and not y for x, y in zip(ok0, exact()))
            if not lost:
                accepted |= part
                E = E2
            elif len(part) > 1:
                part = sorted(part)
                pending += [part[: len(part) // 2], part[len(part) // 2 :]]
        E, errs = apply(accepted)
        if errs:
            raise SystemExit(errs[:2000])
        print(f"  {len(accepted)} of {len(cand)} forms left out without losing a word")
    return E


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
    print(f"sm_{arch} merged: {dict(c)}  exact {100*c['exact']/max(1, len(rows)):.2f}%")
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(BA.config.WORK / f"check_merged_sm{arch}.json", "w"),
    )


if __name__ == "__main__" and "--shadowed-only" in sys.argv:
    # on an existing merged build: replace shadowed roots, recompile, score
    _a = int(sys.argv[1])
    _lid = f"SASS:LE:64:merged_sm{_a}"
    _f = "sass_gen_fields.sinc" if _a >= 70 else "sass_gen64_fields.sinc"
    (L / _f).write_text((L / f"sass_gen_sm{_a}_fields.sinc").read_text())
    if drop_shadowed_roots(_a, _lid, HW[_a][1]):
        import subprocess

        subprocess.run(
            [str(G / "support" / "sleigh"), f"sass_merged_sm{_a}.slaspec"], cwd=L
        )
    _score(_lid, _a, {})
elif __name__ == "__main__":
    import os

    if os.environ.get("PYTHONHASHSEED") != "0":
        # set iteration over strings follows the per-process hash salt; fix it
        # so two builds from the same inputs agree
        os.environ["PYTHONHASHSEED"] = "0"
        os.environ.setdefault("PYTHONUNBUFFERED", "1")  # the logs stay live
        os.execv(sys.executable, [sys.executable] + sys.argv)
    main(int(sys.argv[1]))
