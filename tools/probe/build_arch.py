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
        80: ["sm80"],
        86: ["sm_86"],
        87: ["sm_87"],
        89: ["sm_89"],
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


for _a in (86, 87, 89):  # the Ampere/Ada languages share the sm_80 hand-written files
    HW_FILES[_a] = HW_FILES[80]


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


def _prepare_one(item):
    """Repair / post-process / verify one class model; None if unusable."""
    cls, m, nbad, _bad, err = item
    if m is None:
        return None
    if nbad != 0 and model.numeric_aliases(m):
        nbad = len(model.exactness_failures(model.verify(m, 96)))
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
    if not emit.Emitter.emittable(m):
        return None
    if nbad != 0 and model.exactness_failures(model.verify(m, 128)):
        return None
    return (cls, m)


def prepare(arch: int, R, pkl: str | None = None):
    """Repair / post-process / verify once; returns the emittable models.
    The result is kept next to the source pickle (models_sm<arch>.prepared.pkl)
    and reused while the source is unchanged."""
    import os
    from concurrent.futures import ProcessPoolExecutor

    key = (arch, id(R))
    if key in _PREPARED:
        return _PREPARED[key]
    src = config.WORK / (pkl or f"models_sm{arch}.pkl")
    cache = src.with_suffix(".prepared.pkl")
    if cache.exists() and src.exists() and cache.stat().st_mtime > src.stat().st_mtime:
        keep = pickle.load(open(cache, "rb"))  # written below, from our own models
    else:
        with ProcessPoolExecutor(
            max_workers=int(os.environ.get("BATCH_PROCS", "6"))
        ) as ex:
            keep = [k for k in ex.map(_prepare_one, R, chunksize=4) if k is not None]
        pickle.dump(keep, open(cache, "wb"))
    print(f"{len(keep)} of {len(R)} class models kept")
    _PREPARED[key] = keep
    return keep


GENERIC: dict[int, set] = {}  # arch -> tags whose semantic template failed to compile


def error_tags(errs: str, sinc: Path) -> set[str]:
    """Generated constructor tags named by the sleigh errors in `errs`."""
    bad = sorted({int(x) for x in re.findall(rf"{re.escape(sinc.name)}:(\d+)", errs)})
    if not bad:
        return set()
    text = sinc.read_text().splitlines()
    out = set()
    for ln in bad:
        for k in range(ln - 1, max(ln - 6, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1]) if k - 1 < len(text) else None
            if mm:
                out.add(mm.group(1))
                break
    return out


SKIP: dict[int, set] = {}  # arch -> constructor heads sleigh reports as impossible


def impossible(arch: int, errs: str, sinc: Path) -> bool:
    """Record generated constructors to leave out: patterns that can never
    match, and the duplicate of two forms with one pattern.  True if any were new."""
    lines = sorted(
        {
            int(x)
            for x in re.findall(
                rf"Impossible pattern.*?{re.escape(sinc.name)}:(\d+)", errs
            )
        }
    )
    # two generated forms with one pattern: keep the shallower one (a child
    # alias that repeats another form's pattern adds nothing)
    pairs = re.findall(
        rf"identical patterns:\s*table \"instruction\" constructor from "
        rf"{re.escape(sinc.name)}:(\d+)\s*table \"instruction\" constructor from "
        rf"{re.escape(sinc.name)}:(\d+)",
        errs,
    )
    if not lines and not pairs:
        return False
    text = sinc.read_text().splitlines()

    def depth(ln: int) -> tuple:
        mm = re.match(r"^# (\S+): ", text[ln - 2]) if ln >= 2 else None
        t = mm.group(1) if mm else ""
        return (t.count(".") + t.count("["), ln)

    for a, b in pairs:
        lines.append(max(int(a), int(b), key=depth))
    skip = SKIP.setdefault(arch, set())
    n = len(skip)
    for ln in lines:
        skip.add(text[ln - 1].split(" { build pred_exec;", 1)[0])
    return len(skip) > n


def demote(arch: int, tags: set[str], ov: dict | None) -> bool:
    """Fall back for constructors that do not compile: a transplanted body
    goes first, then the generic template.  False when nothing is left to try."""
    gen = GENERIC.setdefault(arch, set())
    changed = False
    for t in tags:
        if ov is not None and t in ov:
            ov.pop(t)
            changed = True
        elif t not in gen:
            gen.add(t)
            changed = True
    return changed


def emit_arch(arch: int, R, overrides=None) -> emit.Emitter:
    E = emit.Emitter(prefix="p")
    E.sem_generic = GENERIC.setdefault(arch, set())
    E.skip = SKIP.setdefault(arch, set())
    E.special = SPECIAL.setdefault(arch, {})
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
        if re.search(r"^Error|ERROR|onflict|constructor from", ln)
    )


def write_compile(
    arch: int, R, ov: dict | None, compile_fn, spec: str | None = None
) -> tuple:
    """Emit, write and compile; demote constructors that do not compile, and
    resolve pairs of forms whose patterns sleigh cannot tell apart, until it
    compiles clean.  Returns (emitter, errors)."""
    sinc = L / f"sass_gen_sm{arch}.sinc"
    spec = spec or f"sass_gen_sm{arch}.slaspec"
    fields_inc = "sass_gen_fields.sinc" if arch >= 70 else "sass_gen64_fields.sinc"
    rounds = 0
    for _ in range(40):
        E = emit_arch(arch, R, ov)
        E.write(str(L / f"sass_gen_sm{arch}"))
        # the field include inside the token is shared; point it at this arch's fields
        (L / fields_inc).write_text((L / f"sass_gen_sm{arch}_fields.sinc").read_text())
        errs = compile_fn()
        if impossible(arch, errs, sinc):
            print("leaving out impossible or duplicate constructors")
            continue
        tags = error_tags(errs, sinc)
        if tags:
            if not demote(arch, tags, ov):
                break
            print(f"{len(tags)} constructors fall back to simpler semantics")
            continue
        if errs or rounds >= 8:
            break
        rounds += 1
        pairs = conflicts(spec)
        n = resolve(arch, E, pairs, sinc)
        print(f"{len(pairs)} indistinguishable constructor pairs; {n} resolved")
        if not n:
            break
    return E, errs


SPECIAL: dict[int, dict] = {}  # arch -> Emitter.special
PAT_RE = re.compile(
    r'InstructionPattern\{([01. ]+)\} table "instruction" constructor from (\S+?):(\d+)'
)


def conflicts(spec: str) -> list:
    """Pairs of root constructors sleigh reports as indistinguishable:
    [((mask, value, file, line), (mask, value, file, line))]."""
    import tempfile

    with tempfile.TemporaryDirectory(dir=config.TMP) as d:
        p = subprocess.run(
            [str(G / "support" / "sleigh"), "-l", spec, str(Path(d) / "x.sla")],
            cwd=L,
            capture_output=True,
            text=True,
        )
    out, seen = [], set()
    for chunk in (p.stdout + p.stderr).split("cannot be distinguished")[1:]:
        ms = PAT_RE.findall(chunk)[:2]
        if len(ms) < 2:
            continue
        pair = []
        for pat, f, ln in ms:
            bits = pat.replace(" ", "")
            mask = val = 0
            for i, ch in enumerate(bits):
                b = 8 * (i // 8) + 7 - (i % 8)
                if ch in "01":
                    mask |= 1 << b
                    val |= (ch == "1") << b
            pair.append((mask, val, f, int(ln)))
        key = tuple(sorted((x[2], x[3]) for x in pair))
        if key not in seen:
            seen.add(key)
            out.append(tuple(pair))
    return out


def _own_predict(node, w):
    """What node's own constructor displays for w (a constructor shows its
    own text; routing to alias children is sleigh's job, by specificity)."""
    if any(((w >> b) & 1) != v for b, v in node.fixed.items()):
        return None
    a = {gi: model.group_value(w, g.bits) for gi, g in enumerate(node.groups)}
    return node.render(a)


def resolve(arch: int, E: emit.Emitter, pairs: list, sinc: Path) -> int:
    """For each indistinguishable pair of generated forms, sample words in
    their overlap, ask nvdisasm, and give the form that renders them right an
    extra copy restricted to the overlap: that copy is more specific than
    both, so sleigh prefers it there."""
    import random

    import nv

    text = sinc.read_text().splitlines()

    def tag_at(ln):
        for k in range(ln - 1, max(ln - 4, 0), -1):
            mm = re.match(r"^# (\S+): ", text[k - 1])
            if mm:
                return mm.group(1)
        return None

    spec = SPECIAL.setdefault(arch, {})
    added = 0
    log: list[str] = []
    for (ma, va, fa, la), (mb, vb, fb, lb) in pairs:
        if fa != sinc.name or fb != sinc.name or (va ^ vb) & ma & mb:
            continue
        ta, tb = tag_at(la), tag_at(lb)
        na, nb = E.node_of.get(ta), E.node_of.get(tb)
        if na is None or nb is None:
            continue
        mask, val = ma | mb, va | vb
        rng = random.Random(la * 7919 + lb)
        words = []
        for node in (na, nb):
            assigns = [{}] + model._assigns(node, 6, rng)
            # special numeric values too: that is where aliases live
            for gi, g in enumerate(node.groups):
                if g.numeric is not None and not g.numeric.get("float"):
                    assigns += [{gi: v} for v in (0, 1, 2, 4)]
            for a in assigns:
                words.append((node.word_for(a) & ~mask) | val)
        res = nv.decode(arch, words)
        sc = []
        for node in (na, nb):
            ok = 0
            for w, (k, t) in zip(words, res):
                p = _own_predict(node, w)
                if k == "ok" and "INVALID" not in t:
                    ok += p is not None and model.canon(p) == model.canon(t)
            sc.append(ok)
        log.append(f"{ta} | {tb} | {sc[0]} {sc[1]} | {na.text} | {nb.text}")
        valid = sum(1 for k, t in res if k == "ok" and "INVALID" not in t)
        if sc[0] == sc[1] and sc[0] in (0, valid):
            continue  # both wrong, or both right: nothing to choose

        def size(n):
            return 1 + sum(size(c) for c in n.children)

        def under(x, y):  # x is y or in y's subtree
            return x is y or any(under(x, c) for c in y.children)

        if sc[0] != sc[1]:
            a_wins = sc[0] > sc[1]
        elif under(na, nb) != under(nb, na):
            a_wins = under(na, nb)  # the deeper form is the specific one
        elif size(na) != size(nb):
            a_wins = size(na) > size(nb)
        else:
            a_wins = bin(ma).count("1") >= bin(mb).count("1")
        if a_wins:
            tw, mw, ml = ta, ma, mb
        else:
            tw, mw, ml = tb, mb, ma
        extra = {
            b: (val >> b) & 1 for b in range(128) if (ml >> b) & 1 and not (mw >> b) & 1
        }
        if extra and extra not in spec.setdefault(tw, []):
            spec[tw].append(extra)
            added += 1
    (config.TMP / f"conflicts_sm{arch}.txt").write_text("\n".join(log) + "\n")
    return added


def main(arch: int):
    pkl = next(
        (a for a in sys.argv[2:] if not a.startswith("--")), f"models_sm{arch}.pkl"
    )
    # models_sm*.pkl are written by batch.py into PROBE_WORK; never loaded from elsewhere
    R = pickle.load(open(config.WORK / pkl, "rb"))
    ov = None
    if "--transplant" in sys.argv:
        ov = choose_semantics(arch, emit_arch(arch, R))
    E, errs = write_compile(arch, R, ov, lambda: compile_lang(arch))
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
