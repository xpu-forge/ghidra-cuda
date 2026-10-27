"""nvdisasm --binary as a black-box decoding oracle.

decode(arch, words) -> list of (kind, text):
    kind "ok"    nvdisasm rendered the word as `text`
         "blank" nvdisasm accepted the word but printed no instruction text
         "rej"   nvdisasm refused the word (text is its diagnostic)

Words are ints: 128-bit for SM70 and later, 64-bit (instruction only, no
control) for SM50-SM62, which are packed three to a 32-byte bundle behind a
fixed scheduling-control word.  Results are cached on disk per architecture.
"""

from __future__ import annotations

import os
import re
import sqlite3
import subprocess
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor

import config

NVDISASM = config.NVDISASM
TMP = config.TMP
TMP.mkdir(parents=True, exist_ok=True)
CTRL64 = 0x001FC400FE2007F6  # a scheduling-control word nvdisasm accepts on SM5x/SM6x
NOP128 = (0x000FC00000000000 << 64) | 0x0000000000007918
NOP64 = 0x50B0000000070F00
LINE_RE = re.compile(r"/\*([0-9a-f]{4,})\*/\s*(.*?)\s*;?\s*(?:/\*.*)?$")
ERR_RE = re.compile(r"error\s*:\s*(.*?) at address 0x([0-9a-f]+)")
WORKERS = int(os.environ.get("PROBE_WORKERS", "36"))


def is64(arch: int) -> bool:
    return arch < 70


class Cache:
    def __init__(self, arch: int):
        self.path = (
            config.CACHE / f"sm_{arch}.v2.sqlite"
        )  # v2: PC-relative numbers canonicalised
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(self.path, check_same_thread=False, timeout=120)
        self.db.execute("pragma journal_mode=WAL")
        self.db.execute("pragma synchronous=NORMAL")
        self.db.execute(
            "create table if not exists d (w text primary key, k text, t text)"
        )

    def get_many(self, words):
        out = {}
        with self.lock:
            cur = self.db.cursor()
            ws = list({hex(w) for w in words})
            for i in range(0, len(ws), 900):
                part = ws[i : i + 900]
                q = "select w,k,t from d where w in (%s)" % ",".join("?" * len(part))
                for w, k, t in cur.execute(q, part):
                    out[int(w, 16)] = (k, t)
        return out

    def put_many(self, items):
        with self.lock:
            self.db.executemany(
                "insert or replace into d values (?,?,?)",
                [(hex(w), k, t) for w, (k, t) in items],
            )
            self.db.commit()


_caches: dict[int, Cache] = {}


def _cache(arch):
    if arch not in _caches:
        _caches[arch] = Cache(arch)
    return _caches[arch]


def _layout(arch, words):
    """bytes, and the address of each word."""
    if not is64(arch):
        b = b"".join(w.to_bytes(16, "little") for w in words)
        return b, [16 * i for i in range(len(words))]
    out = bytearray()
    addrs = []
    for i in range(0, len(words), 3):
        grp = list(words[i : i + 3])
        out += CTRL64.to_bytes(8, "little")
        for j, w in enumerate(grp):
            addrs.append(len(out))
            out += w.to_bytes(8, "little")
        for _ in range(3 - len(grp)):
            out += NOP64.to_bytes(8, "little")
    return bytes(out), addrs


PCREL_BASE = 0x40000
PC_MARK = "\u00a7"  # marks a PC-relative number, stored as if the word sat at address 0
HEX_RE = re.compile(r"(-?)0x([0-9a-fA-F]+)")


def _run(arch, words, base=0):
    b, addrs = _layout(arch, words)
    with tempfile.NamedTemporaryFile(dir=TMP, suffix=".bin", delete=False) as f:
        f.write(b)
        path = f.name
    try:
        p = subprocess.run(
            [NVDISASM, "-b", f"SM{arch}", "--base-address", hex(base), path],
            capture_output=True,
            text=True,
        )
    finally:
        os.unlink(path)
    return p, addrs


def _decode_batch(arch, words, canonical=True):
    """nvdisasm refuses a whole input when any word is invalid, but names
    every offending address on stderr: mark those words rejected, put a
    filler word the architecture accepts in their place (so the others keep
    their addresses) and run again."""
    words = list(words)
    res: list = [None] * len(words)
    filler = NOP64 if is64(arch) else NOP128
    run = list(words)
    for _ in range(8):
        p, addrs = _run(arch, run)
        if p.returncode == 0:
            break
        bad = set()
        for m in ERR_RE.finditer(p.stderr):
            addr = int(m.group(2), 16)
            if addr in addrs:
                k = addrs.index(addr)
            else:
                k = max(
                    next((j for j, a in enumerate(addrs) if a > addr), len(addrs)) - 1,
                    0,
                )
            if res[k] is None:
                res[k] = ("rej", m.group(1))
            bad.add(k)
        if not bad:
            for i in range(len(words)):
                if res[i] is None:
                    res[i] = ("rej", p.stderr.strip()[:160])
            return res
        for k in bad:
            run[k] = filler
    else:
        return _decode_split(arch, words, canonical)
    seen = _parse(p.stdout, 0)
    live = [j for j in range(len(words)) if res[j] is None]
    need2 = canonical and any(_maybe_pcrel(arch, seen.get(addrs[j], "")) for j in live)
    seen2 = {}
    if need2:
        p2, _ = _run(arch, run, PCREL_BASE)
        seen2 = _parse(p2.stdout, PCREL_BASE)
    for j in live:
        a = addrs[j]
        t = seen.get(a, "")
        if t and need2 and a in seen2:
            t2 = _canonical(t, seen2[a], a)
            _learn(arch, t, t2 != t)
            t = t2
        res[j] = ("ok", t) if t else ("blank", "")
    return res


def _decode_split(arch, words, canonical=True):
    """Fallback: split the input at the first word nvdisasm refuses."""
    words = list(words)
    res: list = [None] * len(words)
    todo = [(0, len(words))]
    while todo:
        lo, hi = todo.pop()
        if lo >= hi:
            continue
        p, addrs = _run(arch, words[lo:hi])
        m = ERR_RE.search(p.stderr)
        if p.returncode != 0:
            if not m:
                for i in range(lo, hi):
                    res[i] = ("rej", p.stderr.strip()[:160])
                continue
            addr = int(m.group(2), 16)
            try:
                k = addrs.index(addr)
            except ValueError:
                k = next((j for j, a in enumerate(addrs) if a > addr), len(addrs)) - 1
                k = max(k, 0)
            res[lo + k] = ("rej", m.group(1))
            todo.append((lo, lo + k))
            todo.append((lo + k + 1, hi))
            continue
        seen = _parse(p.stdout, 0)
        need2 = canonical and any(_maybe_pcrel(arch, seen.get(a, "")) for a in addrs)
        seen2 = {}
        if need2:
            p2, _ = _run(arch, words[lo:hi], PCREL_BASE)
            seen2 = _parse(p2.stdout, PCREL_BASE)
        for j, a in enumerate(addrs):
            t = seen.get(a, "")
            if t and need2 and a in seen2:
                t2 = _canonical(t, seen2[a], a)
                _learn(arch, t, t2 != t)
                t = t2
            res[lo + j] = ("ok", t) if t else ("blank", "")
    return res


_PC_STATS: dict = {}  # (arch, mnemonic) -> [samples checked, pc-relative seen]
_PC_LOCK = threading.Lock()


def _mn(t):
    """The whole mnemonic, modifiers included: RET.ABS takes an absolute
    target and RET.REL a PC-relative one, so they are learned apart."""
    t = re.sub(r"^@!?U?P[T0-9]\s+", "", t.strip())
    return t.split(" ", 1)[0]


def _maybe_pcrel(arch, t):
    """Worth a second decode?  Only texts with hex numbers whose mnemonic has
    either shown a PC-relative number or not been checked 64 times yet."""
    if not t or "0x" not in t:
        return False
    st = _PC_STATS.get((arch, _mn(t)))
    return st is None or st[1] > 0 or st[0] < 64


def _learn(arch, t, pc):
    with _PC_LOCK:
        st = _PC_STATS.setdefault((arch, _mn(t)), [0, 0])
        st[0] += 1
        st[1] += int(pc)


def _parse(out, base):
    seen = {}
    for line in out.splitlines():
        mm = LINE_RE.search(line)
        if mm:
            seen[int(mm.group(1), 16) - base] = mm.group(2).strip()
    return seen


def _canonical(t0, t1, addr):
    """Numbers that move with the base address are PC-relative: rewrite them
    as their value at address 0 and mark them."""
    n0, n1 = list(HEX_RE.finditer(t0)), list(HEX_RE.finditer(t1))
    if len(n0) != len(n1) or HEX_RE.sub("#", t0) != HEX_RE.sub("#", t1):
        return t0
    out, pos = [], 0
    for a, b in zip(n0, n1):
        va = int(a.group(2), 16) * (-1 if a.group(1) else 1)
        vb = int(b.group(2), 16) * (-1 if b.group(1) else 1)
        out.append(t0[pos : a.start()])
        if vb - va == PCREL_BASE:
            v = va - addr
            out.append(PC_MARK + ("-" if v < 0 else "") + "0x%x" % abs(v))
        else:
            out.append(a.group(0))
        pos = a.end()
    out.append(t0[pos:])
    return "".join(out)


def decode_raw(arch: int, words, batch: int = 384):
    """Renderings at the words' actual addresses in the usual layout (no cache,
    no PC-relative canonicalisation) -- for comparing with Ghidra, which sees
    the same layout."""
    words = [int(w) for w in words]
    chunks = [words[i : i + batch] for i in range(0, len(words), batch)]

    def one(ic):
        i, c = ic
        # place the chunk where it sits in the full layout
        return _decode_at(arch, c, i * batch)

    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        outs = list(ex.map(one, enumerate(chunks)))
    return [r for o in outs for r in o]


def _decode_at(arch, words, index0):
    """Decode `words` as if they were words index0.. of a larger layout."""
    pad = [NOP128 if not is64(arch) else NOP64] * index0
    if not words:
        return []
    full = pad + list(words)
    b, addrs = _layout(arch, full)
    # disassemble only our part, at its real address
    b2, addrs2 = (
        _layout(arch, words) if not is64(arch) or index0 % 3 == 0 else (None, None)
    )
    if b2 is None:
        raise ValueError("64-bit chunks must start on a bundle boundary")
    start = addrs[index0] - addrs2[0]
    ws = list(words)
    res = [None] * len(ws)
    lo, hi = 0, len(ws)
    stack = [(0, len(ws))]
    while stack:
        lo, hi = stack.pop()
        if lo >= hi:
            continue
        sub = ws[lo:hi]
        bb, aa = _layout(arch, sub)
        sub_base = (
            start + (addrs2[lo] - addrs2[0]) - (aa[0] - 0)
            if False
            else start + addrs2[lo] - aa[0]
        )
        with tempfile.NamedTemporaryFile(dir=TMP, suffix=".bin", delete=False) as f:
            f.write(bb)
            path = f.name
        try:
            p = subprocess.run(
                [NVDISASM, "-b", f"SM{arch}", "--base-address", hex(sub_base), path],
                capture_output=True,
                text=True,
            )
        finally:
            os.unlink(path)
        m = ERR_RE.search(p.stderr)
        if p.returncode != 0:
            if not m:
                for i in range(lo, hi):
                    res[i] = ("rej", p.stderr.strip()[:160])
                continue
            addr = int(m.group(2), 16) - sub_base
            k = aa.index(addr) if addr in aa else 0
            res[lo + k] = ("rej", m.group(1))
            stack.append((lo, lo + k))
            stack.append((lo + k + 1, hi))
            continue
        seen = _parse(p.stdout, sub_base)
        for j, a in enumerate(aa):
            t = seen.get(a, "")
            res[lo + j] = ("ok", t) if t else ("blank", "")
    return res


def decode(arch: int, words, batch: int = 384):
    words = [int(w) for w in words]
    cache = _cache(arch)
    have = cache.get_many(words)
    need = sorted({w for w in words if w not in have})
    if need:
        chunks = [need[i : i + batch] for i in range(0, len(need), batch)]
        with ThreadPoolExecutor(max_workers=WORKERS) as ex:
            outs = list(ex.map(lambda c: _decode_batch(arch, c), chunks))
        new = [(w, r) for c, o in zip(chunks, outs) for w, r in zip(c, o)]
        cache.put_many(new)
        have.update(dict(new))
    return [have[w] for w in words]
