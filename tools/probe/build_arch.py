"""Emit a standalone generated-only language for one arch and score it.

python3 build_arch.py 80      (needs models_sm80.pkl from batch.py)
"""

from __future__ import annotations

import collections
import itertools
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


HW_BASE = {60: "sass_pascal_base.sinc", 80: "sass_base.sinc"}
# Maxwell shares Pascal's hand-written grammar; which of its constructors a
# Maxwell language keeps is decided word by word like any other arch's
for _a in (50, 52):
    HW_FILES[_a] = HW_FILES[60]
    HW_BASE[_a] = HW_BASE[60]


def hw_language(arch: int) -> str:
    """The hand-written grammar alone, compiled from the files in HW_FILES,
    so the generated layers already installed in the arch's own language do
    not hide the hand-written constructors their words would reach."""
    lid = f"SASS:LE:64:hw_sm{arch}"
    spec = L / f"sass_hw_sm{arch}.slaspec"
    body = "".join(f'@include "{f}"\n' for f in HW_FILES[arch])
    spec.write_text(f'@include "{HW_BASE[arch]}"\n' + body)
    p = subprocess.run(
        [str(G / "support" / "sleigh"), spec.name],
        cwd=L,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0:
        raise SystemExit((p.stdout + p.stderr)[-2000:])
    s = (L / "sass.ldefs").read_text()
    if lid not in s:
        pspec = "sass.pspec" if arch >= 70 else "sass_pascal.pspec"
        s = s.replace(
            "</language_definitions>",
            f"""  <language processor="NVIDIA SASS" endian="little" size="64" variant="hw_sm{arch}" version="1.0"
           slafile="sass_hw_sm{arch}.sla" processorspec="{pspec}" id="{lid}">
    <description>hand-written sm_{arch}</description>
    <compiler name="nvcc" spec="sass.cspec" id="nvcc"/>
  </language>
</language_definitions>""",
        )
        (L / "sass.ldefs").write_text(s)
    return lid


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
    for f in sorted(g for d in config.CORPORA for g in glob.glob(str(d / "*.cubin"))):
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
    lib = TP.Library(L, files, HW_BASE.get(arch))
    import random

    tags = [t for t in E.tags if E.samples.get(t)]
    words, owner = [], []
    for t in tags:
        m = E.model_of[t]
        rng = random.Random(sum(map(ord, t)))
        more = []
        for a in model._assigns(m, 16, rng):
            w = m.word_for(a)
            for b_, v_ in m.fixed.items():
                w = (w & ~(1 << b_)) | (v_ << b_)
            more.append(w)
        for w in E.samples[t] + more:
            words.append(w)
            owner.append(t)
    for w, t in (extra_samples or {}).items():
        words.append(w)
        owner.append(t)
    hw = CT.ctors(hw_language(arch), arch, words)
    ref = nv.decode_raw(arch, words)
    votes = collections.defaultdict(collections.Counter)
    used = collections.defaultdict(set)  # every hand-written root a form's words reach
    reached = collections.defaultdict(list)  # (word, root) per form
    for t, w, (htxt, locs), (k, nt) in zip(owner, words, hw, ref):
        if k != "ok" or not locs:
            continue
        # a word the hand-written grammar decodes as another instruction (its
        # catch-all UNKNOWN, say) says nothing about this form's semantics
        if _base(htxt) != _base(nt):
            continue
        # only words the hand-written grammar renders exactly say what the
        # semantics are; the execution check runs every copy on them
        if gcheck.norm(htxt) == gcheck.norm(nt) or gcheck.float_equiv(nt, htxt):
            used[t].add(locs[0])
            reached[t].append((w, locs[0]))
            votes[t][locs[0]] += 1
    out = {}
    stats = collections.Counter()

    def note(t, why):
        stats[why] += 1
        WHY[t] = why

    real = set((extra_samples or {}).values())
    for t in tags:
        if not votes[t]:
            note(t, "no exact hand-written decode")
            continue
        # one generated form can take words that several hand-written
        # constructors give different semantics (ISETP and ISETP.U32): a body
        # is copied only when every hand-written root its words reach agrees
        if t in FORCE_GENERIC:
            note(t, "ran differently from the hand-written grammar")
            continue
        keep = t in MODE_B
        rs = [lib.rebind(loc, E.optabs_of.get(t, []), keep) for loc in sorted(used[t])]
        optabs = E.optabs_of.get(t, [])

        def unusable(r):
            # operand counts differ, or the body reads an operand the
            # generated form only prints (no export)
            return r is None or any(
                E.opkind.get(o) == "other" and re.search(rf"\b{o}\b", r[0])
                for o in optabs
            )

        if not keep and all(unusable(x) for x in rs):
            # read the hand-written operand tables instead
            keep = True
            rs = [lib.rebind(loc, optabs, True) for loc in sorted(used[t])]
        if len({(x[0], tuple(x[1])) if x else None for x in rs}) > 1:
            note(t, "hand-written constructors disagree")
            # not forms with alias children, which would lose to the split
            # copies; with SPLIT_REAL_ONLY only forms that take compiled
            # code's words (splitting every form can cost more .sla than
            # Ghidra loads; build_merged reverts a round that goes over)
            m = E.model_of.get(t)
            if (
                t not in SPLIT
                and m is not None
                and (t in real or not SPLIT_REAL_ONLY)
                and not m.children
            ):
                ws_, ls_ = zip(*reached[t])
                bits = _splitting_group(m, list(ws_), list(ls_))
                if bits is not None:
                    SPLIT[t] = bits
                    note(t, "split by a group for another round")
            continue
        r = rs[0]
        if r is None:
            note(t, "operand layout differs")
            continue
        # a body that reads an operand the generated form only prints (no
        # export) would fail to produce p-code at decode time
        if any(
            E.opkind.get(o) == "other" and re.search(rf"\b{o}\b", r[0])
            for o in E.optabs_of.get(t, [])
        ):
            note(t, "operand without a value")
            continue
        # fields of another hand-written token get aliases in the generated one
        a = lib.alias_foreign(
            r[0], r[1], "instr128" if arch >= 70 else "instr64", E.prefix
        )
        if a is None:
            note(t, "needs a sub-table of another token")
            continue
        ALIASES.update(a[2])
        CLONES.update(a[3])
        out[t] = (a[0], a[1])
        note(
            t,
            (
                "transplanted, reading the hand-written operand tables"
                if keep
                else "transplanted"
            ),
        )
    # a form left generic whose words some hand-written roots render exactly
    # gets, per such root, a copy restricted to that root's pattern with the
    # root's semantics (unless the copy failed the execution check before)
    main = "instr128" if arch >= 70 else "instr64"
    COPIES.clear()
    for t in tags:
        if (
            t in out
            or t in SPLIT
            and WHY.get(t) == "split by a group for another round"
        ):
            continue
        for loc in sorted(used[t]):
            if (t, loc) in COPY_BAD:
                continue
            r = lib.copy_root(loc, main, E.prefix)
            if r is None:
                continue
            ALIASES.update(r[3])
            CLONES.update(r[4])
            COPIES.setdefault(t, []).append((r[0], r[1]))
            COPY_LOC[(t, len(COPIES[t]) - 1)] = loc
    stats["copies restricted to a hand-written root"] = sum(map(len, COPIES.values()))
    print("semantics:", dict(stats))
    json.dump(WHY, open(config.TMP / f"semantics_sm{arch}.json", "w"), indent=0)
    return out


_PREPARED: dict = {}
FORCE_GENERIC: set = set()  # tags kept to the generic user operation
WHY: dict = {}  # tag -> why choose_semantics gave it the body it has
# tags whose copied body reads the hand-written operand sub-tables (their
# generated operand tables export a plain value where the hand-written ones
# export -|R|, R.H1 or !P, or the body needs their width)
MODE_B: set = set()
CLONES: dict = {}  # copied sub-table -> constructor lines, see transplant
COPIES: dict = {}  # tag -> [(hand-written pattern, body)], see choose_semantics
COPY_LOC: dict = {}  # (tag, copy index) -> the hand-written root it copies
COPY_BAD: set = set()  # (tag, root) copies that ran differently
SKIP: set = set()  # tags left out so the hand-written root decodes their words
ALIASES: dict = {}  # alias field -> (definition, attach or None), see transplant


def check_semantics(arch: int, lid: str, E: emit.Emitter, sinc: Path) -> set[str]:
    """Generated forms whose p-code runs differently from the hand-written
    grammar's on a word both render exactly as nvdisasm does: a precise
    template that ignores a modifier, or a copied body whose operands the
    hand-written sub-tables export differently (a half-word select, a
    negated predicate).  Their sample words and the observed words are run on
    random states (pcodeeval)."""
    import ctors as CT
    import nv
    import pcodeeval as PE

    text = sinc.read_text().splitlines()

    def tag_of(ln: int) -> str | None:
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1])
            if mm:
                return mm.group(1)
        return None

    words = sorted(
        {w for t in E.tags for w in E.samples.get(t, [])}
        | set(observed_words(arch))
        | set(sem_words(arch))
    )
    ref = nv.decode_raw(arch, words)
    got = CT.pcode(lid, arch, words)
    hw = CT.pcode(hw_language(arch), arch, words)
    bad: dict = {}
    CHECKED.clear()
    for w, (k, t), (gt, gl, fall, gp), (ht, _hl, _f, hp) in zip(words, ref, got, hw):
        if k != "ok" or not gl.startswith(sinc.name + ":"):
            continue
        ok = [
            not x.startswith("<none>")
            and (gcheck.norm(x) == gcheck.norm(t) or gcheck.float_equiv(t, x))
            for x in (gt, ht)
        ]
        if not all(ok) or re.search(r"CALLOTHER sass_\w+", gp):
            continue
        tag = tag_of(int(gl.split(":")[1]))
        why = None if gp == hp else PE.equivalent(gp, hp, fall)
        if tag is not None:
            CHECKED.setdefault(tag, []).append((w, why is None))
        if why is not None and tag is not None:
            bad.setdefault(tag, why)
    print(
        f"{len(bad)} generated forms run differently from the hand-written grammar:"
        f" {sorted(bad)[:12]}"
    )
    return set(bad)


CHECKED: dict = {}  # tag -> [(word, p-code right)] from the last check_semantics


def sem_words(arch: int) -> list[int]:
    """Random words of the probed forms ($PROBE_WORK/seeds/semwords_sm<arch>
    .jsonl): checked for p-code like observed words, never scored."""
    sw = config.SEEDS / f"semwords_sm{arch}.jsonl"
    if not sw.exists():
        return []
    return [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in map(json.loads, open(sw))
    ]


def outcome_group(m, checked: list) -> tuple | None:
    """The smallest enumerated group of m whose value alone decides whether
    the form's body is right on a word, when it is right on some and wrong
    on others: split by it, the values it is wrong for go generic."""
    oks = {ok for _w, ok in checked}
    if oks != {True, False}:
        return None
    best = None
    for g in m.groups:
        if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
            continue
        if not g.values or len(g.values) > 64:
            continue
        by: dict = {}
        for w, ok in checked:
            by.setdefault(model.group_value(w, g.bits), set()).add(ok)
        if len(by) > 1 and all(len(x) == 1 for x in by.values()):
            if best is None or len(g.values) < best[0]:
                best = (len(g.values), tuple(g.bits))
    return best[1] if best else None


SPLIT: dict = {}  # tag -> group bits to emit per value (see choose_semantics)
SPLIT_REAL_ONLY = False


def _base(t: str) -> str:
    t = model.strip_guard(t).strip()
    return t.split(" ", 1)[0].split(".", 1)[0] if t else ""


def _splitting_group(m, words: list[int], locs: list[str]) -> tuple | None:
    """The smallest enumerated group of m whose value alone decides which
    hand-written root decodes a word, when the words reach several."""
    best = None
    whole = len(set(locs)) - 1
    for g in m.groups:
        if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
            continue
        if not g.values or len(g.values) > 64:
            continue
        by: dict = {}
        for w, loc in zip(words, locs):
            by.setdefault(model.group_value(w, g.bits), set()).add(loc)
        left = sum(len(x) - 1 for x in by.values())
        # only a group that decides the root alone: splitting further by
        # groups that merely narrow it multiplies forms (and pattern
        # conflicts) without converging; the rest get root-restricted copies
        if len(by) > 1 and left == 0 and whole > 0:
            key = (left, len(g.values))
            if best is None or key < best[0]:
                best = (key, tuple(g.bits))
    return best[1] if best else None


def _reserved(t: str) -> bool:
    return "INVALID" in t or "???" in t


def _prepare_one(item):
    """Repair / post-process / verify one model; None if it is not usable."""
    cls, m, nbad, _bad, err = item
    if m is None or _reserved(m.text):
        # probed from a word nvdisasm prints as a reserved encoding: such a
        # form renders valid words as INVALIDn text
        return None
    m.children = [c for c in m.children if not _reserved(c.text)]
    if nbad != 0:
        model.refit(m)
        model.dedupe_tokens(m)
        nbad = len(model.exactness_failures(model.verify(m, 96)))
    if nbad != 0:
        model.interact_merge(m)
        nbad = len(model.exactness_failures(model.verify(m, 96)))
    if nbad != 0 and model.repair(m) != 0:
        return None
    model.numeric_aliases(m)
    model.post(m)
    for a in getattr(m, "alts", []):
        model.numeric_aliases(a)
        model.post(a)
    if not emit.Emitter.emittable(m):
        return None
    if nbad != 0 and model.exactness_failures(model.verify(m, 128)):
        return None
    return (cls, m)


SRC: dict = {}  # arch -> the models pickle prepare()'s input came from


def _claims(m, w: int) -> bool:
    return any(
        all(((w >> b) & 1) == v for b, v in f.fixed.items())
        for f in [m] + list(getattr(m, "alts", []))
    )


def _unclaimed_one(item):
    import batch

    r = batch.one(item)
    return _prepare_one(r) if r[1] is not None else None


def unclaimed_forms(arch: int, keep: list) -> list:
    """Observed words nvdisasm decodes whose fixed bits no kept model shares
    (a seed class whose first seed decoded as another instruction, or a
    variant the seed never reached): probe them, opcode by opcode, as forms
    of their own, and keep each new form that takes words no earlier one
    took."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    import nv

    words = observed_words(arch)
    res = nv.decode(arch, words)
    todo = [
        w
        for w, (k, t) in zip(words, res)
        if k == "ok" and "INVALID" not in t and not any(_claims(m, w) for _, m in keep)
    ]
    groups: dict = {}
    for w in todo:
        key = (w & 0xFFF, (w >> 91) & 1) if arch >= 70 else ((w >> 48) & 0xFFFF,)
        groups.setdefault(key, []).append(w)
    items = [
        (arch, "obs_" + "_".join(f"{k:x}" for k in key), ws)
        for key, ws in sorted(groups.items())
    ]
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        got = [r for r in ex.map(_unclaimed_one, items) if r is not None]
    want = {
        w: model.canon(model.strip_guard(t))
        for w, (k, t) in zip(words, res)
        if k == "ok"
    }
    left, new = set(todo), []
    for cls, m in sorted(got, key=lambda r: -sum(_claims(r[1], w) for w in todo)):
        took = {w for w in left if _claims(m, w)}
        # a form from a seed that probed into another encoding renders the
        # words it takes wrong: not kept
        if took and all(
            (r := m.predict(w)) is not None and model.canon(r) == want[w] for w in took
        ):
            new.append((cls, m))
            left -= took
    print(
        f"{len(todo)} observed words no model takes, in {len(items)} opcodes:"
        f" {len(new)} new forms, {len(left)} words still untaken"
    )
    return new


def observed_pins(arch: int, keep: list) -> int:
    """A form probed from one seed can treat a bit as ignored that matters for
    other values of its groups (a CAS seed ignores the bit that tells ADD
    from MIN).  Where the observed words a form takes split into ones it
    renders right and ones it renders wrong on one such bit, pin the bit to
    the right words' value; the others are left to other forms."""
    import nv

    words = observed_words(arch)
    res = nv.decode(arch, words)
    want = {
        w: model.canon(model.strip_guard(t))
        for w, (k, t) in zip(words, res)
        if k == "ok" and "INVALID" not in t
    }
    by: dict = {}
    for _cls, m in keep:
        for f in [m] + list(getattr(m, "alts", [])):
            for w, t in want.items():
                r = f.predict(w)
                if r is None:
                    continue
                g = f.route(w)
                by.setdefault(id(g), (g, [], []))[
                    1 if model.canon(r) == t else 2
                ].append(w)
    n = 0
    for g, right, wrong in by.values():
        if not wrong or not right:
            continue
        for b in sorted(getattr(g, "ignored", [])):
            vr = {(w >> b) & 1 for w in right}
            vw = {(w >> b) & 1 for w in wrong}
            if len(vr) == 1 and vr != vw and len(vw) == 1:
                g.fixed[b] = vr.pop()
                g.ignored = [x for x in g.ignored if x != b]
                n += 1
                break
    print(f"{n} forms pinned on a bit their observed words show is not ignored")
    return n


def _walk(m):
    yield m
    for c in m.children:
        yield from _walk(c)
    for a in getattr(m, "alts", []):
        yield from _walk(a)


def observed_rescues(arch: int, keep: list) -> int:  # noqa: C901
    """An observed word the most specific form whose fixed bits it matches
    renders wrong (or SLEIGH, choosing that form, decodes to nothing), while
    another form renders it right: that form gets a copy restricted to the
    first form's fixed bits, plus a bit that tells the words apart from the
    ones the first form renders right, so the copy is the more specific."""
    import nv

    words = observed_words(arch)
    res = nv.decode(arch, words)
    want = {
        w: model.canon(model.strip_guard(t))
        for w, (k, t) in zip(words, res)
        if k == "ok" and "INVALID" not in t
    }
    forms = [f for _c, m in keep for f in _walk(m)]
    mv = {
        id(f): (
            sum(1 << b for b in f.fixed),
            sum(v << b for b, v in f.fixed.items()),
        )
        for f in forms
    }

    def claims(f, w):
        mask, val = mv[id(f)]
        return (w & mask) == val

    def right(f, w):
        r = f.predict(w)
        return r is not None and model.canon(r) == want[w]

    pairs: dict = {}
    for w in want:
        cl = [f for f in forms if claims(f, w)]
        if not cl:
            continue
        steal = max(cl, key=lambda f: len(f.fixed))
        if right(steal, w):
            continue
        good = [f for f in cl if f is not steal and right(f, w)]
        if good:
            r = max(good, key=lambda f: len(f.fixed))
            pairs.setdefault((id(steal), id(r)), (steal, r, []))[2].append(w)
    n = 0
    for steal, r, wrong in pairs.values():
        ok = [w for w in want if claims(steal, w) and right(steal, w)]
        base = {**steal.fixed, **r.fixed}
        # the fewest further bits (up to three) on which every wrong word
        # agrees and no word the first form renders right does
        free = [
            b
            for b in range(128 if arch >= 70 else 64)
            if b not in base and len({(w >> b) & 1 for w in wrong}) == 1
        ]
        found = None
        for size in (0, 1, 2, 3):
            for combo in itertools.combinations(free, size):
                vals = {b: (wrong[0] >> b) & 1 for b in combo}
                if not any(
                    all(((w >> b) & 1) == v for b, v in vals.items()) for w in ok
                ):
                    found = vals
                    break
            if found is not None:
                break
        if found is None:
            continue
        bits = {**base, **found}
        r.__dict__.setdefault("rescue_bits", []).append(bits)
        n += 1
    print(f"{n} copies for observed words a more specific form takes and renders wrong")
    return n


def observed_words(arch: int) -> list[int]:
    recs = [json.loads(ln) for ln in open(config.SEEDS / f"sm_{arch}.jsonl")]
    return sorted(
        {
            model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
            for r in recs
            if r.get("compute", True)
        }
        | set(corpus_words(arch))
    )


def prepare(arch: int, R):
    """Repair / post-process / verify once; returns the emittable models.

    The models are spread over BATCH_PROCS processes (verification is seeded
    per model, so the result does not depend on the order).  When SRC names
    the pickle R came from, the result is kept next to it and reused while it
    is newer than that pickle, model.py and this file."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    key = (arch, id(R))
    if key in _PREPARED:
        return _PREPARED[key]
    memo = None
    src = SRC.get(arch)
    if src is not None:
        memo = src.with_name(src.stem + ".prepared.pkl")
        newest = max(
            src.stat().st_mtime,
            *((ROOT / f).stat().st_mtime for f in ("model.py", "build_arch.py")),
        )
        if memo.exists() and memo.stat().st_mtime > newest:
            # written by this function from our own batch.py output
            keep = pickle.load(open(memo, "rb"))
            print(f"{len(keep)} of {len(R)} class models kept (memo)")
            _PREPARED[key] = keep
            return keep
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        keep = [k for k in ex.map(_prepare_one, R, chunksize=2) if k is not None]
    keep = keep + unclaimed_forms(arch, keep)
    observed_pins(arch, keep)
    observed_rescues(arch, keep)
    print(f"{len(keep)} of {len(R)} class models kept")
    _PREPARED[key] = keep
    if memo is not None:
        pickle.dump(keep, open(memo, "wb"))
    return keep


def emit_arch(arch: int, R, overrides=None) -> emit.Emitter:
    E = emit.Emitter(prefix="p")
    E.ctrl_slot = arch < 70
    E.split = SPLIT
    E.force_generic = FORCE_GENERIC
    E.copies = COPIES
    E.skip = SKIP
    for name, (d, at) in sorted(ALIASES.items()):
        E.fields[name] = d
        if at:
            E.attach.append(at)
            E._attached[name] = "hw"
    for name, lines in CLONES.items():
        E.tables[name] = lines
    if overrides:
        E.sem_override = overrides
    for cls, m in prepare(arch, R):
        E.model_tree(m, cls)
    return E


def compile_lang(arch: int) -> str:
    base = "sass_base.sinc" if arch >= 70 else "sass_pascal_base.sinc"
    body = f'@include "sass_gen_sm{arch}.sinc"\n'
    (L / f"sass_gen_sm{arch}.slaspec").write_text(f'@include "{base}"\n' + body)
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


def conflict_report(spec: str) -> str:
    """`sleigh -l` output: pairs of constructors whose patterns SLEIGH
    cannot order.  SLEIGH then picks one silently; the other's words may
    not decode."""
    import tempfile

    with tempfile.TemporaryDirectory(dir=config.TMP) as d:
        p = subprocess.run(
            [str(G / "support" / "sleigh"), "-l", spec, str(Path(d) / "x.sla")],
            cwd=L,
            capture_output=True,
            text=True,
        )
    return p.stdout + p.stderr


def conflicts(spec: str) -> list[tuple[str, str]]:
    out = []
    for blk in conflict_report(spec).split("cannot be distinguished")[1:]:
        locs = re.findall(r"constructor from (\S+:\d+)", blk)[:2]
        if len(locs) == 2:
            out.append(tuple(sorted(locs)))
    return sorted(set(out))


def resolve_conflicts(
    E: emit.Emitter, arch: int, spec: str, write, budget=None
) -> None:
    """Specialise generated constructors until SLEIGH can order them all.
    `write` re-writes the language files; `budget()` (when given) says
    whether the written language is still small enough to load, and a round
    that breaks it is undone."""
    sinc = f"sass_gen_sm{arch}.sinc"
    for _ in range(40):
        before = list(E.ctors)
        rep = conflict_report(spec)
        if "identical patterns" in rep:
            n = E.drop_identical(rep, sinc)
            print(f"dropped {n} constructors with a pattern identical to a better one")
            write()
            if n:
                continue
        n = E.resolve_conflicts(rep, sinc)
        if not n:
            break
        print(f"specialised {n} constructors to resolve pattern conflicts")
        write()
        if budget is not None and not budget():
            print("that round makes the language too large to load: undone")
            E.ctors = before
            write()
            break
    for _ in range(8):
        rep = conflict_report(spec)
        if "identical patterns" not in rep or not E.drop_identical(rep, sinc):
            break
        write()
    print(f"pattern conflicts left: {len(conflicts(spec))}")


def main(arch: int):
    SRC[arch] = config.WORK / (
        f"models_sm{arch}.pkl"
        if len(sys.argv) < 3 or sys.argv[2].startswith("--")
        else sys.argv[2]
    )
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
    print(
        f"emitted {len(E.ctors)} constructors, {len(E.tables)} tables, {len(E.fields)} fields;"
        f" {len(getattr(E, 'dup_conflicts', []))} same-pattern/different-display pairs dropped"
    )

    def rewrite():
        E.write(str(L / f"sass_gen_sm{arch}"))
        (L / fields_inc).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())

    compile_lang(arch)  # writes the .slaspec the conflict report reads
    resolve_conflicts(E, arch, f"sass_gen_sm{arch}.slaspec", rewrite)
    errs = compile_lang(arch)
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
        f"sm_{arch} generated-only: {dict(c)}  exact {100*c['exact']/max(1, len(rows)):.2f}%"
    )
    json.dump(
        [(hex(w), t, g, v) for w, t, g, v in rows],
        open(config.WORK / f"check_sm{arch}.json", "w"),
    )


if __name__ == "__main__":
    main(int(sys.argv[1]))
