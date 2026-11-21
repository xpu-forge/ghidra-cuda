"""Emit a standalone generated-only language for one arch and score it.

python3 build_arch.py 80      (needs models_sm80.pkl from batch.py)
"""

from __future__ import annotations

import collections
import json
import os
import pickle
import random
import re
import subprocess
import sys
import zlib
from concurrent.futures import ProcessPoolExecutor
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
    **{
        a: [
            "sass_int.sinc",
            "sass_float.sinc",
            "sass_memory.sinc",
            "sass_control.sinc",
            "sass_volta.sinc",
            "sass_turing.sinc",
            "sass_hopper.sinc",
            "sass_blackwell.sinc",
            "sass_misc.sinc",
        ]
        for a in (100, 101, 103, 120, 121)
    },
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
    75: [
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_volta.sinc",
        "sass_turing.sinc",
        "sass_misc.sinc",
    ],
    70: [
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_volta.sinc",
        "sass_misc.sinc",
    ],
    72: [
        "sass_int.sinc",
        "sass_float.sinc",
        "sass_memory.sinc",
        "sass_control.sinc",
        "sass_volta.sinc",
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


for _a in (86, 87, 89):  # the Ampere/Ada languages share the sm_80 hand-written files
    HW_FILES[_a] = HW_FILES[80]
# Maxwell shares Pascal's hand-written grammar; which of its roots a Maxwell
# language keeps is decided word by word like any other arch's
for _a in (50, 52):
    HW_FILES[_a] = HW_FILES[60]


def corpus_words(arch: int) -> list[int]:
    import glob
    import subprocess

    import nv

    fam = {
        80: ["sm80"],
        86: ["sm_86"],
        87: ["sm_87"],
        89: ["sm_89"],
        90: ["sm_90"],
        75: ["sm_75"],
        70: ["sm_70"],
        72: ["sm_72"],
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
    arch: int,
    E: emit.Emitter,
    extra_samples: dict | None = None,
    real: set | None = None,
) -> dict:
    """tag -> (body, extra pattern symbols) from the hand-written grammar.

    extra_samples maps more words to the forms that decode them; real names
    the forms that may be split (by default, those of extra_samples)."""
    import collections

    import ctors as CT
    import nv
    import transplant as TP

    files = HW_FILES.get(arch)
    if not files:
        return {}
    lib = TP.Library(L, files)
    import random

    tags = [t for t in E.tags if E.samples.get(t)]
    words, owner = [], []
    for t in tags:
        rng = random.Random(sum(map(ord, t)))
        more = [E.models[t].word_for(a) for a in model._assigns(E.models[t], 16, rng)]
        for w in E.samples[t] + more:
            words.append(w)
            owner.append(t)
    for w, t in (extra_samples or {}).items():
        words.append(w)
        owner.append(t)
    hw = CT.ctors(f"SASS:LE:64:sm_{arch}", arch, words)
    ref = nv.decode_raw(arch, words)
    votes = collections.defaultdict(collections.Counter)
    used = collections.defaultdict(set)  # every hand-written root a form's words reach
    reached = collections.defaultdict(list)  # (word, root) per form
    for t, w, (htxt, locs), (k, nt) in zip(owner, words, hw, ref):
        if k != "ok" or not locs:
            continue
        # a root that decodes the word as another instruction (another
        # modifier set, or the catch-all) says nothing about this one's
        # semantics
        ha, na = model.strip_guard(htxt).split(), model.strip_guard(nt).split()
        if not ha or not na or ha[0] != na[0]:
            continue
        used[t].add(locs[0])
        reached[t].append((w, locs[0]))
        if gcheck.same_meaning(nt, htxt):
            votes[t][locs[0]] += 1
    out = {}
    stats = collections.Counter()
    if real is None:
        real = set((extra_samples or {}).values())

    def note(t, key, detail=None):
        stats[key] += 1
        REASON[t] = (key, detail)

    for t in tags:
        if not votes[t]:
            note(t, "no exact hand-written decode")
            continue
        # one generated form can take words that several hand-written
        # constructors give different semantics (ISETP.GT and ISETP.NE): a
        # body is copied only when every hand-written root its words reach
        # agrees on it
        rs = [lib.rebind(loc, E.optabs_of.get(t, [])) for loc in sorted(used[t])]
        if len({(x[0], tuple(x[1])) if x else None for x in rs}) > 1:
            note(t, "hand-written constructors disagree", sorted(used[t]))
            # only forms that take compiled code's words (splitting every form
            # costs more .sla than Ghidra can load); alias children are split
            # by the same group when emitted (Emitter.model_tree)
            if t not in SPLIT and t in E.models and (t in real or SPLIT_ALL[0]):
                ws_, ls_ = zip(*reached[t])
                bits = _splitting_group(
                    E.models[t], list(ws_), list(ls_), partial=SPLIT_ALL[0]
                )
                if bits is not None:
                    SPLIT[t] = bits
                    note(t, "split by a group for another round", bits)
                    continue
            # the bodies may differ only in how they are written: offer each
            # in turn (most-used root first) to the p-code check, which keeps
            # one only if it acts like the hand-written grammar on every word
            n_by = collections.Counter(loc for _, loc in reached[t])
            roots = sorted(used[t], key=lambda x: (-n_by[x], x))
            cands = _candidates(lib, E, t, roots)
            k = CHOICE.get(t, 0)
            if k < min(len(cands), MAX_CHOICES):
                out[t] = cands[k][0]
                if cands[k][1]:
                    OFFERED_HW.add(t)
                note(t, "roots disagree: body offered to the p-code check", k)
            continue
        r = rs[0]
        cands = _candidates(lib, E, t, sorted(used[t]))
        k = CHOICE.get(t, 0)
        if k >= len(cands):
            if r is None:
                note(t, "operand layout differs", sorted(used[t]))
            elif _valueless(E, t, r):
                # a body that reads an operand the generated form only prints
                # (no export) would fail to produce p-code at decode time
                note(t, "operand without a value", _valueless_ops(E, t, r))
            else:
                note(t, "transplant failed the p-code check")
            continue
        out[t] = cands[k][0]
        if cands[k][1]:
            OFFERED_HW.add(t)
        note(t, "transplanted" if k == 0 else f"transplanted (body {k + 1})")
    print("semantics:", dict(stats))
    return out


_PREPARED: dict = {}
SPLIT: dict = {}  # tag -> group bits to emit per value (see choose_semantics)
NOSPLIT: set = set()  # forms whose split pieces clashed: always emitted whole
SPLIT_ALL = [False]  # split any form, not only those of extra_samples
SPLIT_BEFORE: dict = {}  # SPLIT before the latest semantics round
GENERIC: set = set()  # tags whose p-code differed from the hand-written grammar's
CHOICE: dict = {}  # tag -> index of the hand-written body to offer next
MAX_CHOICES = 3  # bodies offered to one form before it keeps generic semantics
REASON: dict = {}  # tag -> (why it has the semantics it has, detail)
OFFERED_HW: set = set()  # tags offered a body that reads hand-written sub-tables
HWCOPY: dict = {}  # tag -> [(root pattern, root body)]: copies on a root's words
HWCOPY_LOC: dict = {}  # tag -> [root location] parallel to HWCOPY
HWCOPY_REFUSED: set = set()  # (tag, root location) whose copy did not compile


def _candidates(lib, E: emit.Emitter, t: str, roots: list) -> list:
    """Bodies to offer, in order: each root's with the operands rebound to
    the generated operand tables, then each root's reading the operands
    through its own sub-tables.  (body, extra), uses own sub-tables."""
    out = []
    for keep in (False, True):
        for loc in roots:
            r = lib.rebind(loc, E.optabs_of.get(t, []), keep_hw=keep)
            if r is None or _valueless(E, t, r) or any(r == c for c, _ in out):
                continue
            out.append((r, keep))
    return out


def _valueless_ops(E: emit.Emitter, t: str, r) -> list:
    """The printed text of the operands a body reads that export no value."""
    return [
        E.tables[o][0].split(" is ")[0].split(": ", 1)[-1]
        for o in E.optabs_of.get(t, [])
        if E.opkind.get(o) == "other" and re.search(rf"\b{o}\b", r[0])
    ]


def _valueless(E: emit.Emitter, t: str, r) -> bool:
    """A body that reads an operand the generated form only prints (no
    export) would fail to produce p-code at decode time."""
    return any(
        E.opkind.get(o) == "other" and re.search(rf"\b{o}\b", r[0])
        for o in E.optabs_of.get(t, [])
    )


EXCUSED: collections.Counter = collections.Counter()  # last verify_semantics
_CONFIRMED: set | None = None
_CONTRADICTED: set | None = None


_HWOK: set | None = None


def _handwritten_ok() -> set:
    """Contradicted mnemonics whose hand-written body ships: the A100
    confirmed it, or (DFMA) it differs only by the second rounding p-code
    cannot avoid, since it has no fused multiply-add."""
    global _HWOK
    if _HWOK is None:
        f = Path(__file__).resolve().parent / "hw_handwritten_ok_sm80.json"
        _HWOK = set(json.loads(f.read_text())) if f.exists() else set()
    return _HWOK


def _contradicted() -> set:
    """Mnemonics whose template the A100 contradicted on sm_80 (rounding,
    NaN and overflow cases of DFMA/F2I/I2F, VOTE's warp ballot)."""
    global _CONTRADICTED
    if _CONTRADICTED is None:
        f = Path(__file__).resolve().parent / "hw_contradicted_sm80.json"
        _CONTRADICTED = set(json.loads(f.read_text())) if f.exists() else set()
    return _CONTRADICTED


def _confirmed() -> set:
    """Mnemonics (with modifiers) whose template the A100 confirmed on sm_80."""
    global _CONFIRMED
    if _CONFIRMED is None:
        f = Path(__file__).resolve().parent / "hw_confirmed_sm80.json"
        _CONFIRMED = set(json.loads(f.read_text())) if f.exists() else set()
    return _CONFIRMED


def _excuse(entry) -> str | None:
    """Why a template's difference from the hand-written body is no defect of
    the template, or None."""
    _w, t, why, gops, hops = entry
    if why == ("contradicted on the A100",):
        return None
    if any("CALLOTHER" in o for o in hops) and not any("CALLOTHER" in o for o in gops):
        return "hand-written opaque"
    d = why[0] if isinstance(why, tuple) and why and isinstance(why[0], list) else None
    if d and all(x[2] is None for x in d):
        return "hand-written writes less"
    mn = t.split()[1] if t.startswith("@") else t.split()[0]
    if mn in _confirmed():
        return "hardware-confirmed"
    return None


def verify_semantics(arch: int, lang: str, gen_sinc: Path, words: list[int]):
    """Per generated tag: words checked, and the words whose p-code acts
    differently from the hand-written language's.  Only words both languages
    render exactly like nvdisasm are compared; a generic body (a sass_* user
    operation) is not compared, it keeps data flow only."""
    import collections

    import ctors as CT
    import nv
    import pcode_check as PC

    text = gen_sinc.read_text().splitlines()
    tag_at = {}
    for i, ln in enumerate(text, 1):
        mm = re.match(r"^# (\S+): ", ln)
        if mm:
            t = mm.group(1)
            # a copy keeps its own tag, so a copy that acts differently is
            # the copy's fault, not its form's
            tag_at[i + 1] = t if "@" in t else t.split("!")[0]
    # random words of the probed forms (not only the observed ones): a body
    # right for the widths the observed words use can be wrong for others
    sw = config.SEEDS / f"semwords_sm{arch}.jsonl"
    if sw.exists():
        words = list(words) + [
            model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
            for r in map(json.loads, open(sw))
        ]
    words = sorted(set(words))
    ref = nv.decode_raw(arch, words)
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(3) as ex:
        f_own = ex.submit(CT.ctors, lang, arch, words, 6000)
        f_gp = ex.submit(PC.pcode, lang, arch, words)
        f_hp = ex.submit(PC.pcode, f"SASS:LE:64:sm_{arch}", arch, words)
        own, gp, hp = f_own.result(), f_gp.result(), f_hp.result()
    special = PC.special_offsets([o for _, o in gp] + [o for _, o in hp])
    checked = collections.defaultdict(list)  # tag -> [(word, same)]
    bad = collections.defaultdict(list)
    stats = collections.Counter()
    todo = []
    for w, (k, t), (_txt, locs), (gt, gops), (ht, hops) in zip(words, ref, own, gp, hp):
        if k != "ok" or model.reserved(t):
            continue
        if not locs or not locs[0].startswith(gen_sinc.name + ":"):
            continue
        tag = tag_at.get(int(locs[0].split(":")[1]))
        n = gcheck.norm(t)
        if tag is None or not (gcheck.norm(gt) == n or gcheck.float_equiv(t, gt)):
            continue
        if not gcheck.same_meaning(t, ht):
            continue
        if PC.is_generic(gops) and not PC.is_generic(hops):
            stats["generic"] += 1
            continue
        todo.append((w, t, tag, gops, hops))
    eq = PC.equivalent_many([(g, h) for _w, _t, _tag, g, h in todo], special)
    for (w, t, tag, gops, hops), (ok, why) in zip(todo, eq):
        mn_ = t.split()[1] if t.startswith("@") else t.split()[0]
        if mn_ in _contradicted() and not (
            mn_ in _handwritten_ok() and tag not in TRUSTED
        ):
            # the A100 contradicts both the template and the hand-written body
            # of this mnemonic: no body is right, whichever the form has
            ok, why = False, ("contradicted on the A100",)
        checked[tag].append((w, ok))
        stats["same" if ok else "different"] += 1
        if not ok:
            bad[tag].append((w, t, why, gops, hops))
    # a template fitted on the A100 may act differently from the hand-written
    # body only where the hand-written body says nothing (an opaque user
    # operation), says less (outputs it leaves unwritten), or where the A100
    # confirmed the template's form (hw_confirmed_sm80.json); any other
    # difference leaves the form generic
    excused = collections.Counter()
    trusted = [t for t in bad if t in TRUSTED]
    for t in trusted:
        rest = []
        for e in bad[t]:
            k = _excuse(e)
            if k:
                excused[k] += 1
            else:
                rest.append(e)
        if rest:
            bad[t] = rest
        else:
            del bad[t]
    if trusted:
        print(
            f"{len(trusted)} template forms differ from the hand-written p-code: "
            f"{dict(excused)}; {sum(1 for t in trusted if t in bad)} of them generic"
        )
    EXCUSED.clear()
    EXCUSED.update(excused)
    print(f"p-code check: {dict(stats)}; {len(bad)} forms differ")
    n = len(list(config.TMP.glob(f"pcode_check_sm{arch}_*.json")))
    config.TMP.mkdir(parents=True, exist_ok=True)
    (config.TMP / f"pcode_check_sm{arch}_{n}.json").write_text(
        json.dumps(
            {
                t: [(f"{w:032x}", txt, repr(why), g, h) for w, txt, why, g, h in v[:3]]
                for t, v in bad.items()
            },
            indent=1,
        )
    )
    return checked, bad


_REG_RE = re.compile(r"^[-!|~]*(U?R\d+|RZ|URZ|U?P\d|PT|UPT|SR_\w+|B\d+)\b")


def _modifier_text(x: str) -> bool:
    """A group value that names a mode, not an operand: '', '.MOD', or a bare
    mode word right after the mnemonic's dot (MUFU.COS, VOTE.ALL)."""
    if x == "" or x.startswith("."):
        return True
    return bool(re.match(r"^[A-Z][A-Z0-9_]*$", x)) and not _REG_RE.match(x)


def _splitting_group(
    m, words: list[int], locs: list, partial: bool = False
) -> tuple | None:
    """The smallest enumerated group of m whose value decides which
    hand-written root decodes a word, when the words reach several.  With
    partial, failing that, the group that best narrows the roots per value
    (ISETP's comparison, when its boolean operation also picks the root):
    the forms it gives are split again in a later round."""
    best = None
    narrow = None
    total = len(set(locs))
    for g in m.groups:
        if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
            continue
        if not g.values or len(g.values) > 64:
            continue
        # only modifier groups: a register or other operand value never
        # decides which instruction a word is
        if not all(_modifier_text(x) for segs in g.values.values() for x in segs):
            continue
        # nor a reuse hint, which changes nothing the instruction does
        if all(x in ("", ".reuse") for segs in g.values.values() for x in segs):
            continue
        by: dict = {}
        for w, loc in zip(words, locs):
            by.setdefault(model.group_value(w, g.bits), set()).add(loc)
        if len(by) > 1 and all(len(x) == 1 for x in by.values()):
            if best is None or len(g.values) < len(best[1]):
                best = (tuple(g.bits), g.values)
        elif len(by) > 1:
            worst = max(len(x) for x in by.values())
            if worst < total:
                key = (worst, len(g.values))
                if narrow is None or key < narrow[0]:
                    narrow = (key, tuple(g.bits))
    if best:
        return best[0]
    return narrow[1] if partial and narrow else None


def _prepare_one(item):
    """Repair / post-process / verify one model; None if it is not usable."""
    cls, m, nbad, _bad, err = item
    if m is None:
        return None
    if nbad != 0:
        model.refit(m)
        model.dedupe_tokens(m)
        nbad = len(model.exactness_failures(model.verify(m, 96)))
    if nbad != 0:
        model.interact_merge(m)
        nbad = len(model.exactness_failures(model.verify(m, 96)))
    if nbad != 0:
        model.repair(m)
        if model.wrong_renderings(model.verify(m, 128)) and model.prune_wrong(m):
            return None
    model.numeric_aliases(m)
    model.pin_special_numbers(m)
    model.post(m)
    # a child form emit cannot express goes; its words, which the parent
    # declines, are left to other forms rather than losing the whole model
    if prune_unemittable(m):
        nbad = -1  # re-verify below
    if not emit.Emitter.emittable(m):
        return None
    if (
        nbad != 0
        and model.wrong_renderings(model.verify(m, 128))
        and model.prune_wrong(m)
    ):
        return None
    return (cls, m)


def prepare(arch: int, R, src: Path | None = None):
    """Repair / post-process / verify once; returns the emittable models.

    With `src` (the models pickle R came from) the result is kept next to it
    and reused while it is newer than both that pickle and model.py."""
    key = (arch, id(R))
    if key in _PREPARED:
        return _PREPARED[key]
    memo = None
    if src is not None:
        memo = src.with_name(src.stem + ".prepared.pkl")
        newest = max(src.stat().st_mtime, (ROOT / "model.py").stat().st_mtime)
        if memo.exists() and memo.stat().st_mtime > newest:
            # written by this function from our own batch.py output
            keep = pickle.load(open(memo, "rb"))
            print(f"{len(keep)} of {len(R)} class models kept (memo)")
            chk = config.SEEDS / f"checked_sm{arch}.jsonl"
            if chk.exists() and chk.stat().st_mtime > memo.stat().st_mtime:
                # words checked after the memo was made: learn them now
                keep = observed_feedback(arch, keep, checked_words(arch))
                pickle.dump(keep, open(memo, "wb"))
            _PREPARED[key] = keep
            return keep
    expanded = []
    for cls, m, nbad, _bad, err in R:
        expanded.append((cls, m, nbad, _bad, err))
        for i, a in enumerate(getattr(m, "alternates", []) if m else []):
            expanded.append((f"{cls}#{i + 1}", a, 0, [], None))
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        keep = [k for k in ex.map(_prepare_one, expanded, chunksize=2) if k is not None]
    keep = observed_feedback(arch, keep)
    print(f"{len(keep)} of {len(R)} class models kept")
    _PREPARED[key] = keep
    if memo is not None:
        pickle.dump(keep, open(memo, "wb"))
    return keep


def extra_words(arch: int) -> list[int]:
    """More observed words, if $PROBE_WORK/seeds/extra_sm<arch>.jsonl exists
    (words near the seed words that nvdisasm accepts): they shape the forms
    like the seed words do but are not scored as probe words."""
    p = config.SEEDS / f"extra_sm{arch}.jsonl"
    if not p.exists():
        return []
    return [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in map(json.loads, open(p))
    ]


def checked_words(arch: int) -> list[int]:
    """Words from the random-word check that the installed grammar rendered
    wrongly, if $PROBE_WORK/seeds/checked_sm<arch>.jsonl exists; like the
    extra words they shape forms and are not scored as probe words."""
    p = config.SEEDS / f"checked_sm{arch}.jsonl"
    if not p.exists():
        return []
    return [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in map(json.loads, open(p))
    ]


def observed_words(arch: int) -> list[int]:
    recs = [json.loads(ln) for ln in open(config.SEEDS / f"sm_{arch}.jsonl")]
    return sorted(
        {model.normalise_seed(r["lo"] | (r["hi"] << 64), arch) for r in recs}
        | set(corpus_words(arch))
        | set(extra_words(arch))
        | set(checked_words(arch))
    )


_EFF: dict = {}  # id(model) -> effective pattern, while observed_feedback runs


def sleigh_owner(m, w: int):
    """The form of m's tree that SLEIGH would pick for w: the deepest whose
    effective pattern matches (children are more specific than parents)."""
    eff = _EFF.get(id(m))
    if eff is None:
        eff = _EFF[id(m)] = emit.Emitter.effective(m)
    if not matches(eff, w):
        return None
    for c in m.children:
        o = sleigh_owner(c, w)
        if o is not None:
            return o
    return m


def _unclaimed_one(item):
    import batch

    arch, cls, ws = item
    c, m, nbad, bad, err = batch.one((arch, cls, ws))
    out = []
    for i, f in enumerate([m] + list(getattr(m, "alternates", []) if m else [])):
        r = _prepare_one(
            (f"{cls}#{i}" if i else cls, f, nbad if i == 0 else 0, [], err)
        )
        if r is not None:
            out.append(r)
    return out


def unclaimed_forms(arch: int, words: list[int], prefix: str = "obs_") -> list:
    """Observed words nvdisasm decodes that no model's pattern takes (a field
    the seed's probe held fixed, such as a destination at its zero register,
    takes another value in real code): probe each opcode's words as forms of
    their own."""
    groups: dict = {}
    for w in words:
        key = (w & 0xFFF, (w >> 91) & 1) if arch >= 70 else ((w >> 48) & 0xFFFF,)
        groups.setdefault(key, []).append(w)
    items = [
        (arch, prefix + "_".join(f"{k:x}" for k in key), ws)
        for key, ws in sorted(groups.items())
    ]
    with ProcessPoolExecutor(max_workers=int(os.environ.get("BATCH_PROCS", "6"))) as ex:
        new = [r for rs in ex.map(_unclaimed_one, items) for r in rs]
    print(
        f"{len(words)} unclaimed observed words in {len(items)} opcodes: {len(new)} forms"
    )
    return new


def prune_unemittable(m) -> int:
    """Drop child forms with a group emit cannot express (it would be emitted
    as the seed's literal text with no constraint on its bits); returns how
    many."""
    n = len(m.children)
    m.children = [c for c in m.children if emit.Emitter.emittable(c)]
    n -= len(m.children)
    for c in m.children:
        n += prune_unemittable(c)
    return n


def observed_feedback(arch: int, keep: list, words: list | None = None) -> list:
    """Check every kept model against every observed word (seed and corpus
    words) whose pattern it matches as SLEIGH sees it.  Random verification
    starts from the model's seed, so it can miss a word whose other fields
    put it in a context the seed's neighbourhood never reaches (an offset of
    0 next to a real register, when the seed's register was RZ).  For each
    word the matching form renders wrongly or cannot render: probe a child
    from that word, pinned at its special number or at the enumerated value
    the form lacks; failing that, decline the value that causes a wrong
    rendering.  Words still wrong are counted."""
    import nv

    _EFF.clear()
    if words is None:
        words = observed_words(arch)
    ref = dict(zip(words, nv.decode(arch, words)))
    by_op: dict = {}
    for i, (cls, m) in enumerate(keep):
        op = tuple(m.fixed.get(b) for b in range(1, 12))
        by_op.setdefault(op, []).append(i)
    fixed_n = 0
    unresolved: set = set()
    unclaimed: list = []

    def child_from(owner, w, bits) -> bool:
        pins = dict(getattr(owner, "pinned", {}))
        pins.update({b: (w >> b) & 1 for b in bits})
        try:
            c = model.probe(arch, w, owner.width, owner.guard_bits, pins)
        except Exception:
            return False
        model.post(c)
        if not emit.Emitter.emittable(c):
            return False
        if model.wrong_renderings(model.verify(c, 64)) and model.prune_wrong(c, 64):
            return False
        owner.children.insert(0, c)
        return True

    def context_group(owner, w):
        """The enumerated group of owner that, set back to the seed's value,
        makes owner render w right: the context the rendering depends on."""
        nv.decode(arch, model.reset_candidates(owner, w))  # one run, then cached
        for g in owner.groups:
            if g.numeric is not None or getattr(g, "literal", False) or not g.bits:
                continue
            v = model.group_value(w, g.bits)
            sv = model.group_value(owner.seed, g.bits)
            if v == sv or v not in g.values:
                continue
            w2 = w
            for kk, b in enumerate(g.bits):
                w2 = (w2 & ~(1 << b)) | (((sv >> kk) & 1) << b)
            k2, t2 = nv.decode(arch, [w2])[0]
            p2 = owner.predict(w2)
            if k2 == "ok" and p2 is not None and model.canon(p2) == model.canon(t2):
                return g, v
        return None

    for w in words:
        k, t = ref[w]
        if k != "ok" or model.reserved(t):
            continue
        want = model.canon(model.strip_guard(t))
        cands = by_op.get(tuple((w >> b) & 1 for b in range(1, 12)), [])
        claims = []
        for i in cands + by_op.get((None,) * 11, []):
            cls, m = keep[i]
            owner = sleigh_owner(m, w)
            if owner is None:
                continue
            r = own_render(owner, w)
            claims.append((len(_EFF[id(owner)]), i, owner, r))
        if not claims:
            unclaimed.append(w)
            continue
        right = [o for _, _, o, r in claims if r is not None and model.canon(r) == want]
        if right:
            # some form renders it right (ordering between forms is settled
            # after compiling); one that renders it wrongly declines the
            # value that makes it wrong when the right form takes that value,
            # so the two need no ordering (TXQ's .B words, whose third operand
            # prints ???255 where the plain form's prints RZ)
            # a form that renders it wrongly gets a child form pinned at the
            # value of the group its rendering depends on (TXQ's .B words,
            # whose third operand prints ???255 where the plain form's prints
            # RZ), so the order SLEIGH picks between the forms does not matter
            for _, _, owner, r in claims:
                if r is not None and model.canon(r) != want:
                    gv = context_group(owner, w)
                    if gv is not None and child_from(owner, w, gv[0].bits):
                        _EFF.pop(id(owner), None)
                        fixed_n += 1
            continue
        # the most specific claimer learns the word
        _, i, owner, r = max(claims, key=lambda c: c[0])
        cls, m = keep[i]
        done = False
        for g in owner.groups:
            if getattr(g, "literal", False) or not g.bits:
                continue
            v = model.group_value(w, g.bits)
            if g.numeric is not None:
                hit = v in model.special_values(len(g.bits))
            else:
                hit = v not in g.values
            if hit and child_from(owner, w, g.bits):
                done = True
                break
        if not done and r is not None:
            # the enumerated value that, set back to the seed's, makes the
            # rendering right is the one this form must decline
            gv = context_group(owner, w)
            if gv is not None:
                # the value may only change how another field prints (a
                # number signed in one mode): a child pinned at it keeps the
                # value instead of losing it
                if not child_from(owner, w, gv[0].bits):
                    gv[0].values.pop(gv[1])
                    gv[0].rejected.add(gv[1])
                done = True
        _EFF.pop(id(owner), None)
        o2 = sleigh_owner(m, w)
        r2 = own_render(o2, w) if o2 is not None else None
        if r2 is not None and model.canon(r2) == want:
            fixed_n += 1
        elif r2 is not None:
            unresolved.add(cls)
    # forms from a later pass (checked words) need tags of their own: two
    # forms with one tag cannot be told apart when their patterns clash
    tags = {c for c, _ in keep}
    prefix = "obs_"
    while any(t.startswith(prefix) for t in tags):
        prefix = "chk" + prefix
    keep = keep + unclaimed_forms(arch, unclaimed, prefix)
    out = []
    for cls, m in keep:
        prune_unemittable(m)
        if not emit.Emitter.emittable(m):
            continue
        if model.wrong_renderings(model.verify(m, 96)) and model.prune_wrong(m):
            continue
        out.append((cls, m))
    print(
        f"observed words: {fixed_n} fixed; still rendered wrongly by "
        f"{len(unresolved)} models; {len(keep) - len(out)} models dropped after re-verifying"
    )
    return out


SKIP: set[str] = set()


def _renders(arch: int, E, ta: str, tb: str) -> tuple[int, int]:
    """How many words drawn from either form each of two forms renders as
    nvdisasm does.  Two verified forms can share a pattern while one of them
    lacks values of a group (a seed that never reached them), so the other
    renders more of the shared words."""
    import random

    import nv

    ma, mb = (E.models.get(t.split("!", 1)[0]) for t in (ta, tb))
    if ma is None or mb is None:
        return 0, 0
    ws = []
    for t, m in ((ta, ma), (tb, mb)):
        rng = random.Random(sum(map(ord, t)))
        ws += [m.word_for(a) for a in model._assigns(m, 24, rng)]
    ref = nv.decode(arch, ws)
    out = []
    for m in (ma, mb):
        n = 0
        for w, (k, t) in zip(ws, ref):
            if k != "ok":
                continue
            r = m.predict(w)
            n += r is not None and model.canon(r) == model.canon(model.strip_guard(t))
        out.append(n)
    return out[0], out[1]


def clashes(errs: str, sinc: Path, E=None, arch: int = 0) -> set[str]:
    """Tags to leave out so no two generated constructors share a pattern.

    SLEIGH refuses constructors whose expanded patterns coincide.  Of each
    clashing pair keep the form that renders more of both forms' words as
    nvdisasm does (given the emitter); on a tie keep the less specialised
    form (fewer child or expansion steps in its tag), and the earlier one."""
    text = sinc.read_text().splitlines()

    def tag_at(ln: int) -> str | None:
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                return mm.group(1)
        return None

    def text_at(ln: int) -> str:
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# \S+: (.*)$", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                return mm.group(1)
        return ""

    out = set()
    name = re.escape(sinc.name)
    for a, b in re.findall(
        rf"constructor from {name}:(\d+)\s+table \S+ constructor from {name}:(\d+)",
        errs,
    ):
        ta, tb = tag_at(int(a)), tag_at(int(b))
        if not ta or not tb or ta == tb:
            continue
        # a form printing nvdisasm's ??? placeholder goes first, then an
        # overlap copy, then the more specialised form
        da, db = (
            1000 * ("???" in text_at(int(ln)))
            + 100 * t.count("!")
            + t.count(".")
            + t.count("[")
            for t, ln in ((ta, a), (tb, b))
        )
        ra, rb = _renders(arch, E, ta, tb) if E is not None else (0, 0)
        # a copy on a hand-written root goes before the form it copies; a
        # copy is left out by its head (its index may change)
        _c, _r, _d, ln, t = max(
            ("@" in ta, -ra, da, int(a), ta),
            ("@" in tb, -rb, db, int(b), tb),
        )
        out.add(text[ln - 1].split(" { build pred_exec;", 1)[0] if "@" in t else t)
    return out


SRC: dict[int, Path] = {}  # arch -> models pickle, for prepare's memo
# an extra layer over another arch's language (build_extra.py): its own
# symbol prefix, and only the classes the base arch refuses
EMIT_PREFIX = ["p"]
EMIT_ONLY: list = [None]
# forms whose body is a template checked against the GPU (semantics.SELECTED):
# the hand-written grammar is not their reference, so a difference from it
# neither makes them generic nor brings a copy of its body
TRUSTED: set = set()


def emit_arch(arch: int, R, overrides=None) -> emit.Emitter:
    E = emit.Emitter(prefix=EMIT_PREFIX[0])
    E.ctrl_slot = arch < 70
    # aliases and sub-table copies the hand-written bodies of another token
    # need (transplant.MAIN, sm_5x/6x only)
    import transplant as TP

    for name, (d, at) in sorted(TP.ALIASES.items()):
        E.fields[name] = d
        if at:
            E.attach.append(at)
            E._attached[name] = "hw"
    for name, lines in TP.CLONES.items():
        if name not in TP.BAD_CLONES:
            E.tables[name] = list(lines)
    E.skip = SKIP
    E.extras = EXTRAS
    for t in NOSPLIT:
        SPLIT.pop(t, None)
    E.split = SPLIT
    E.generic = GENERIC
    E.hwcopies = HWCOPY
    if overrides:
        E.sem_override = overrides
    for cls, m in prepare(arch, R, SRC.get(arch)):
        if EMIT_ONLY[0] is None or cls in EMIT_ONLY[0]:
            # a tag is one word in the `# tag: text` comments the build
            # reads back (a seed class may be named `I RED`)
            E.model_tree(m, re.sub(r"\s+", "_", cls))
    TRUSTED.clear()
    TRUSTED.update(E.trusted)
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
        if re.search(r"^Error|ERROR|onflict|constructor from", ln)
    )


EXTRAS: dict = {}  # tag -> overlap constraints, kept across re-emissions


def impossible(errs: str, sinc: Path) -> set[str]:
    """Heads of generated constructors whose pattern SLEIGH reports can never
    match (a constraint contradicting one of its own operand tables): they
    decode nothing, so they are left out."""
    lines = {
        int(x)
        for x in re.findall(rf"Impossible pattern.*?{re.escape(sinc.name)}:(\d+)", errs)
    }
    if not lines:
        return set()
    text = sinc.read_text().splitlines()
    return {text[ln - 1].split(" { build pred_exec;", 1)[0] for ln in lines}


# Ghidra cannot load a .sla that inflates past 16 MiB.  The install adds
# constructors the build does not see (sass_gen_sm<arch>_x.sinc and the
# body patches), so a language with them builds against a lower limit:
# PROBE_SLA_RESERVE_MIB is what the install measured to add.
GEN_LIMIT_MIB = 15.5 - float(__import__("os").environ.get("PROBE_SLA_RESERVE_MIB", "0"))


def gen_mib(arch: int) -> float:
    """Inflated size of the generated layer's compiled language."""
    sla = L / f"sass_gen_sm{arch}.sla"
    if not sla.exists():
        return 0.0
    d = sla.read_bytes()
    return len(zlib.decompress(d[d.index(b"x") :])) / 2**20


def keep_fitting(arch: int, R, ov, compile_fn, snap) -> tuple[emit.Emitter, str]:
    """Restore EXTRAS and SPLIT to `snap`, then add back the latest round's
    overlap copies and splits in halves, keeping each part whose language
    still compiles within GEN_LIMIT_MIB."""
    ex0, sp0 = snap
    items = [
        ("x", t, o) for t, v in EXTRAS.items() for o in v if o not in ex0.get(t, [])
    ]
    items += [("s", t, b) for t, b in SPLIT.items() if sp0.get(t) != b]

    def apply(part):
        EXTRAS.clear()
        EXTRAS.update({k: list(v) for k, v in ex0.items()})
        SPLIT.clear()
        SPLIT.update(sp0)
        for kind, t, v in part:
            if kind == "x":
                EXTRAS.setdefault(t, []).append(v)
            else:
                SPLIT[t] = v
        E = emit_arch(arch, R, ov)
        return E, compile_fn(E)

    accepted: list = []
    pending = [items]
    while pending:
        part = pending.pop()
        _E, e = apply(accepted + part)
        if not e and gen_mib(arch) <= GEN_LIMIT_MIB:
            accepted += part
        elif len(part) > 1:
            pending += [part[len(part) // 2 :], part[: len(part) // 2]]
    E, errs = apply(accepted)
    print(
        f"{len(accepted)} of {len(items)} copies and splits kept within the size limit"
    )
    return E, errs


def impossible_tags(errs: str, sinc: Path) -> set[str]:
    """Tags of the generated constructors SLEIGH reports as impossible."""
    lines = {
        int(x)
        for x in re.findall(rf"Impossible pattern.*?{re.escape(sinc.name)}:(\d+)", errs)
    }
    if not lines:
        return set()
    text = sinc.read_text().splitlines()
    out = set()
    for ln in lines:
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                out.add(mm.group(1))
                break
    return out


def resolve_clashes(
    arch: int, R, ov, compile_fn, spec: str | None = None
) -> tuple[emit.Emitter, str]:
    """Re-emit, leaving out one form of each identical-pattern pair, until
    the language compiles or no clash is left; then, given the slaspec, order
    the overlaps SLEIGH cannot order by itself."""
    E = emit_arch(arch, R, ov)
    errs = compile_fn(E)
    orders = 0
    snap = None
    # long chains of child forms can clash pair by pair
    for _ in range(48):
        sinc = L / f"sass_gen_sm{arch}.sinc"
        c = clashes(errs, sinc, E, arch) - SKIP
        imp = impossible(errs, sinc) - SKIP
        # a piece of a split form that clashes (its value's pattern equals an
        # alias child's) or cannot match would take the piece's other words
        # with it: keep the form whole instead, and leave its body to the
        # p-code check
        pieces = set(c) | impossible_tags(errs, sinc)
        unsplit = {
            mm.group(1)
            for t in pieces
            if (mm := re.match(r"^(.*)\[\d+\]$", t)) and mm.group(1) in SPLIT
        }
        if unsplit:
            print(
                f"not splitting {len(unsplit)} forms whose pieces clash or cannot match"
            )
            for t in unsplit:
                SPLIT.pop(t, None)
                NOSPLIT.add(t)
            E = emit_arch(arch, R, ov)
            errs = compile_fn(E)
            continue
        if imp:
            print(f"leaving out {len(imp)} constructors whose patterns cannot match")
            SKIP.update(imp)
        if c:
            print(f"leaving out {len(c)} forms whose patterns clash with another form")
            SKIP.update(c)
        if not (c or imp) and (errs or spec is None or orders >= 4):
            break
        if not (c or imp):
            if gen_mib(arch) > GEN_LIMIT_MIB:
                # Ghidra cannot load the generated layer to check it: undo the
                # last round's copies and splits and stop ordering
                print(
                    f"generated .sla {gen_mib(arch):.2f} MiB: keeping the last"
                    " round's copies and splits that fit"
                )
                if not snap:
                    break
                E, errs = keep_fitting(arch, R, ov, compile_fn, snap)
                break
            snap = (
                {k: list(v) for k, v in EXTRAS.items()},
                dict(SPLIT),
            )
            orders += 1
            n = order_overlaps(arch, E, spec)
            if INTERCEPT_WORDS.get(arch):
                n += repair_intercepts(arch, E, INTERCEPT_WORDS[arch])
                n += ghidra_holes(
                    arch, E, list(INTERCEPT_WORDS[arch]) + sem_words(arch)
                )
            if not n:
                break
        E = emit_arch(arch, R, ov)
        errs = compile_fn(E)
    return E, errs


def pattern_bits(pat: str) -> dict[int, int]:
    """InstructionPattern{...} text (bytes low first, each printed MSB first)
    -> {bit: value} for its constrained bits."""
    out = {}
    for i, byte in enumerate(pat.split()):
        for j, ch in enumerate(byte):
            if ch in "01":
                out[8 * i + 7 - j] = int(ch)
    return out


def unordered_pairs(spec: str, gen: str) -> list[tuple[int, int, dict, dict]]:
    """Generated constructor pairs whose patterns overlap with neither a
    special case of the other.  SLEIGH orders such a pair arbitrarily (it
    reports them only under -l), so either may win the overlap."""
    p = subprocess.run(
        [str(G / "support" / "sleigh"), "-l", spec],
        cwd=L,
        capture_output=True,
        text=True,
    )
    txt = p.stdout + p.stderr
    # a constructor with a context constraint (islot on sm_5x/6x) prints as
    # DisjointPattern{context : instruction}; only the instruction bits matter
    rx = re.compile(
        r"(?:InstructionPattern\{|DisjointPattern\{[01. ]+ : )([01. ]+)\}"
        r" table \S+ constructor from (\S+):(\d+)"
    )
    out, seen = [], set()
    for blk in txt.split("cannot be distinguished")[1:]:
        ms = rx.findall(blk)[:2]
        if len(ms) < 2 or ms[0][1] != gen or ms[1][1] != gen:
            continue
        (pa, _, la), (pb, _, lb) = ms
        key = tuple(sorted((int(la), int(lb))))
        if key in seen:
            continue
        seen.add(key)
        out.append((int(la), int(lb), pattern_bits(pa), pattern_bits(pb)))
    return out


def own_render(m, w: int) -> str | None:
    """A form's own rendering of w (no routing to its children)."""
    for b, v in m.fixed.items():
        if ((w >> b) & 1) != v:
            return None
    return m.render({gi: model.group_value(w, g.bits) for gi, g in enumerate(m.groups)})


def order_overlaps(arch: int, E: emit.Emitter, spec: str) -> int:
    """For each unordered pair, decode one word of the overlap with nvdisasm
    and give the form that renders it right a copy restricted to the overlap,
    which SLEIGH then prefers to both.  Returns the number of copies added."""
    import nv

    sinc = L / f"sass_gen_sm{arch}.sinc"
    text = sinc.read_text().splitlines()

    def tag_at(ln):
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                return mm.group(1)
        return None

    pairs = unordered_pairs(spec, sinc.name)
    todo = []
    for la, lb, pa, pb in pairs:
        ta, tb = tag_at(la), tag_at(lb)
        if not ta or not tb or "!" in ta or "!" in tb:
            continue
        ma, mb = E.models.get(ta), E.models.get(tb)
        if ma is None or mb is None:
            continue
        both = dict(pa)
        both.update(pb)
        # several words of the overlap, not one: a copy covers the whole
        # overlap, so its form must render every one of them right (a base
        # register at RZ prints [RZ] at offset 0 but an address otherwise)
        rng = random.Random(zlib.crc32((ta + "|" + tb).encode()))
        seeds = [ma.seed, mb.seed]
        seeds += [x.word_for(a) for x in (ma, mb) for a in model._assigns(x, 4, rng)]
        ws = []
        for w in seeds:
            for b, v in both.items():
                w = (w & ~(1 << b)) | (v << b)
            if w not in ws:
                ws.append(w)
        todo.append((ta, tb, ma, mb, pa, pb, ws))
    allw = sorted({w for t in todo for w in t[-1]})
    ref = dict(zip(allw, nv.decode(arch, allw)))
    added = 0
    for ta, tb, ma, mb, pa, pb, ws in todo:
        good = [w for w in ws if ref[w][0] == "ok" and not model.reserved(ref[w][1])]
        if not good:
            continue

        def right(m, w):
            r = own_render(m, w)
            want = model.canon(model.strip_guard(ref[w][1]))
            return r is not None and model.canon(r) == want

        oka = all(right(ma, w) for w in good)
        okb = all(right(mb, w) for w in good)
        if oka == okb:
            continue
        win, other = (ta, pb) if oka else (tb, pa)
        ex = E.extras.setdefault(win, [])
        if other not in ex:
            ex.append(other)
            added += 1
    print(f"{len(pairs)} unordered constructor pairs; {added} overlap copies added")
    return added


def order_hw_overlaps(arch: int, E: emit.Emitter, spec: str, lid: str) -> int:
    """Generated forms against kept hand-written roots (sm_5x/6x): for each
    pair `sleigh -l` cannot order, where the generated form renders every
    sampled word of the overlap as nvdisasm does and the root, which Ghidra
    then picks, renders one of them wrongly, the form gets a copy restricted
    to the root's pattern, which SLEIGH prefers.  Returns the copies added."""
    import ctors as CT
    import nv

    sinc = L / f"sass_gen_sm{arch}.sinc"
    gen = sinc.name
    text = sinc.read_text().splitlines()

    def tag_at(ln):
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                return mm.group(1)
        return None

    p = subprocess.run(
        [str(G / "support" / "sleigh"), "-l", spec],
        cwd=L,
        capture_output=True,
        text=True,
    )
    rx = re.compile(
        r"(?:InstructionPattern\{|DisjointPattern\{[01. ]+ : )([01. ]+)\}"
        r" table \S+ constructor from (\S+):(\d+)"
    )
    todo, seen = [], set()
    for blk in (p.stdout + p.stderr).split("cannot be distinguished")[1:]:
        ms = rx.findall(blk)[:2]
        if len(ms) < 2 or (ms[0][1] == gen) == (ms[1][1] == gen):
            continue
        (pg, _, lg), (ph, fh, lh) = ms if ms[0][1] == gen else ms[::-1]
        if not fh.startswith(f"m{arch}_"):
            continue
        t = tag_at(int(lg))
        if not t or "!" in t or "@" in t or "%" in t:
            continue
        m = E.models.get(t)
        if m is None or (t, fh, lh) in seen:
            continue
        seen.add((t, fh, lh))
        a, b = pattern_bits(pg), pattern_bits(ph)
        both = {**a, **b}
        if any(a.get(k, v) != v for k, v in b.items()):
            continue
        rng = random.Random(zlib.crc32(f"{t}|{fh}:{lh}".encode()))
        ws = []
        for w in [m.seed] + [m.word_for(x) for x in model._assigns(m, 8, rng)]:
            for k, v in both.items():
                w = (w & ~(1 << k)) | (v << k)
            if w not in ws:
                ws.append(w)
        todo.append((t, m, f"{fh}:{lh}", b, ws))
    allw = sorted({w for x in todo for w in x[-1]})
    if not allw:
        return 0
    ref = dict(zip(allw, nv.decode(arch, allw)))
    got = dict(zip(allw, CT.ctors(lid, arch, allw)))
    added = 0
    for t, m, loc, b, ws in todo:
        good = [w for w in ws if ref[w][0] == "ok" and not model.reserved(ref[w][1])]
        if not good:
            continue
        want = {w: model.canon(model.strip_guard(ref[w][1])) for w in good}
        if not all(
            (r := own_render(m, w)) is not None and model.canon(r) == want[w]
            for w in good
        ):
            continue
        # the root takes some of them and renders it wrongly
        lost = [
            w
            for w in good
            if got[w][1]
            and got[w][1][0] == loc
            and not gcheck.same_meaning(ref[w][1], got[w][0])
        ]
        if not lost:
            continue
        ex = E.extras.setdefault(t, [])
        if b not in ex:
            ex.append(b)
            added += 1
    print(f"{len(todo)} generated/hand-written pairs unordered; {added} copies added")
    return added


def matches(eff: dict[int, int], w: int) -> bool:
    return all(((w >> b) & 1) == v for b, v in eff.items())


INTERCEPT_WORDS: dict[int, list[int]] = {}  # arch -> words to check


def value_words(E: emit.Emitter, per: int = 1) -> list[int]:
    """For every generated form, words that set each value of each enumerated
    group in turn (once with the other groups at the seed, and `per` times
    with them random): a body checked only on the values the observed and
    random words happened to use can still be wrong for the others (a .U8
    store written two bytes wide, REDG.DEC taken as an increment)."""
    out: set[int] = set()
    for tag, m in sorted(E.models.items()):
        rng = random.Random(zlib.crc32(("values|" + tag).encode()))
        for gi, g in enumerate(m.groups):
            if g.numeric is not None or not g.values or getattr(g, "literal", False):
                continue
            for v in sorted(g.values):
                out.add(m.word_for({gi: v}))
                for a in model._assigns(m, per, rng):
                    a[gi] = v
                    out.add(m.word_for(a))
    return sorted(out)


def sem_words(arch: int) -> list[int]:
    """Random words of the probed forms ($PROBE_WORK/seeds/semwords_sm<arch>
    .jsonl), checked like observed words but never scored."""
    sw = config.SEEDS / f"semwords_sm{arch}.jsonl"
    if not sw.exists():
        return []
    return [
        model.normalise_seed(r["lo"] | (r["hi"] << 64), arch)
        for r in map(json.loads, open(sw))
    ]


def ghidra_holes(arch: int, E: emit.Emitter, words: list[int]) -> int:
    """Forms Ghidra picks for words they cannot render.

    SLEIGH chooses a constructor by its pattern, in which a sub-table only
    counts for the bits all its constructors agree on, and does not fall back
    when a sub-table then has no entry: the word decodes as nothing (or the
    form is wrong for it).  Decode the words with the compiled language; for
    each word Ghidra renders differently from nvdisasm, if the constructor it
    picked is a generated form lacking the word's value of an enumerated
    group, split that form by the group, so the group's bits are part of each
    piece's pattern and the word goes to a form that has the value.  Returns
    the number of forms split."""
    import ctors as CT
    import nv

    lid = register_language(arch)
    sinc = L / f"sass_gen_sm{arch}.sinc"
    text = sinc.read_text().splitlines()
    tag_line = {}
    for i, ln in enumerate(text, 1):
        mm = re.match(r"^# (\S+): ", ln)
        if mm:
            tag_line[i + 1] = mm.group(1)
    words = sorted(set(words))
    got = CT.ctors(lid, arch, words)
    ref = nv.decode(arch, words)
    n = 0
    for w, (gtxt, locs), (k, t) in zip(words, got, ref):
        if k != "ok" or model.reserved(t):
            continue
        if model.canon(gtxt or "") == model.canon(model.strip_guard(t)):
            continue
        if not locs or not locs[0].startswith(sinc.name + ":"):
            continue
        tag = tag_line.get(int(locs[0].split(":")[1]), "")
        if not tag or "!" in tag or "@" in tag or tag in SPLIT:
            continue
        m = E.models.get(tag)
        if m is None or any(((w >> b) & 1) != v for b, v in m.fixed.items()):
            continue
        for g in m.groups:
            if (
                g.numeric is None
                and not getattr(g, "literal", False)
                and g.bits
                and g.values
                and model.group_value(w, g.bits) not in g.values
            ):
                SPLIT[tag] = tuple(g.bits)
                n += 1
                break
    print(f"{n} forms split where Ghidra picked them for a word they lack")
    return n


def repair_intercepts(arch: int, E: emit.Emitter, words: list[int]) -> int:
    """Words a form renders right but that another form takes.

    SLEIGH chooses a constructor by its pattern, in which a sub-table only
    counts for the bits all its constructors agree on; a form with holes in
    a sub-table can therefore take a word it cannot decode, and the word
    decodes as nothing.  For each word decoded wrongly or not at all, find a
    form whose own rendering is right and give it a copy constrained by the
    effective patterns of every form that also claims the word, so the copy
    is the most specific of them.  Returns the number of copies added."""
    import ctors as CT
    import nv

    lid = register_language(arch)
    sinc = L / f"sass_gen_sm{arch}.sinc"
    text = sinc.read_text().splitlines()
    tag_line = {}
    for i, ln in enumerate(text, 1):
        mm = re.match(r"^# (\S+): ", ln)
        if mm:
            tag_line[i + 1] = mm.group(1)
    got = CT.ctors(lid, arch, words)
    ref = nv.decode(arch, words)
    forms = [(t, m, emit.Emitter.effective(m)) for t, m in E.models.items()]
    added = 0
    for w, (gtxt, locs), (k, t) in zip(words, got, ref):
        if k != "ok" or model.reserved(t):
            continue
        want = model.canon(model.strip_guard(t))
        owner = None
        if locs and locs[0].startswith(sinc.name + ":"):
            owner = tag_line.get(int(locs[0].split(":")[1]), "")
            om = E.models.get(owner.split("!")[0])
            r = own_render(om, w) if om is not None else None
            if r is not None and model.canon(r) == want:
                continue
        elif locs:
            continue  # a hand-written constructor: build_merged decides those
        right, claim = None, []
        for tag, m, eff in forms:
            if not matches(eff, w):
                continue
            r = own_render(m, w)
            if r is not None and model.canon(r) == want:
                right = right or tag
            else:
                claim.append(eff)
        if right is None or not claim:
            continue
        extra = {}
        for eff in claim:
            extra.update(eff)
        extra = {b: (w >> b) & 1 for b in extra}
        ex = E.extras.setdefault(right, [])
        if extra not in ex:
            ex.append(extra)
            added += 1
    print(f"{added} copies added for words another form takes")
    return added


def write_fields(arch: int) -> None:
    """The field include inside the shared token: the union of every arch's
    generated fields of that width, so each arch's languages still compile
    after another arch was built.  A field's name encodes its bits (and its
    name list), so equal names are equal definitions."""
    wide = arch >= 70
    lines = set()
    for f in L.glob("sass_gen_sm*_fields.sinc"):
        a = int(re.match(r"sass_gen_sm(\d+)_fields", f.name).group(1))
        if (a >= 70) == wide:
            lines.update(x for x in f.read_text().splitlines() if x.strip())
    inc = "sass_gen_fields.sinc" if wide else "sass_gen64_fields.sinc"
    (L / inc).write_text("\n".join(sorted(lines)) + "\n")


def _write_gen(arch: int, E: emit.Emitter) -> None:
    E.write(str(L / f"sass_gen_sm{arch}"))
    write_fields(arch)


def main(arch: int):
    gcheck.for_arch(arch)
    if arch < 70:
        import transplant as TP

        TP.MAIN[0] = "instr64"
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
        write_fields(arch)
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

    # the field include inside instr128 is shared; point it at this arch's fields
    def build(Em):
        _write_gen(arch, Em)
        return compile_lang(arch)

    E, errs = resolve_clashes(
        arch,
        R,
        ov if "--transplant" in sys.argv else None,
        build,
        f"sass_gen_sm{arch}.slaspec",
    )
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
        if config.wanted(r)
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
