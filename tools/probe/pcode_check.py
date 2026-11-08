"""P-code of decoded words, and a small interpreter to compare two languages'
p-code for one word: both run on the same random machine states, and what
each leaves behind (registers and memory written, branches taken, user
operations called) must be the same.  This is how the generated layer's
semantics are checked against the hand-written grammar's.

PcodeAt.java prints each operation as `out = OPCODE in...`, a varnode as
`space[0xoffset]:size(register name)` and the space of a LOAD/STORE as
`space(name)`.
"""

import math
import os
import re
import struct
import tempfile
import zlib
from pathlib import Path

import ghd
import nv

VN = re.compile(r"^(\w+)\[0x([0-9a-f]+)\]:(\d+)(?:\(([^)]*)\))?$")
SPECIAL = {"RZ": 0, "URZ": 0, "PT": 1, "UPT": 1}


class Stop(Exception):
    pass


def parse(op):
    out = None
    if " = " in op:
        o, op = op.split(" = ", 1)
        out = vn(o)
    toks = op.split()
    mn, rest = toks[0], toks[1:]
    user = space = None
    if mn == "CALLOTHER":
        user, rest = rest[0], rest[1:]
    if mn in ("LOAD", "STORE"):
        space, rest = rest[0][6:-1], rest[1:]
    return out, mn, user, space, [vn(x) for x in rest]


def vn(s):
    m = VN.match(s)
    if not m:
        raise ValueError(s)
    return (m.group(1), int(m.group(2), 16), int(m.group(3)), m.group(4))


class State:
    def __init__(self, seed, special):
        self.seed = seed
        self.mem = {}  # (space, byte offset) -> byte
        self.written = {}  # (space, off) -> True for non-unique writes
        self.events = []
        self.special = special  # register byte offsets that read as constants

    def byte(self, sp, off):
        k = (sp, off)
        if k in self.mem:
            return self.mem[k]
        if sp == "register" and off in self.special:
            return self.special[off]
        return zlib.crc32(f"{self.seed}:{sp}:{off}".encode()) & 0xFF

    def read(self, v):
        sp, off, size, _ = v
        if sp == "const":
            return off & ((1 << (8 * size)) - 1)
        return self.readm(sp, off, size)

    def readm(self, sp, off, size):
        return int.from_bytes(
            bytes(self.byte(sp, off + i) for i in range(size)), "little"
        )

    def write(self, v, val):
        sp, off, size, _ = v
        self.writem(sp, off, size, val)

    def writem(self, sp, off, size, val):
        if sp == "const":
            return  # a write to a constant (an RZ destination) is discarded
        val &= (1 << (8 * size)) - 1
        for i, b in enumerate(val.to_bytes(size, "little")):
            self.mem[(sp, off + i)] = b
            if sp != "unique":
                self.written[(sp, off + i)] = True


def sx(v, size):
    b = 8 * size
    v &= (1 << b) - 1
    return v - (1 << b) if v >> (b - 1) else v


FMT = {2: "<e", 4: "<f", 8: "<d"}


def fl(v, size):
    return struct.unpack(FMT[size], v.to_bytes(size, "little"))[0]


def tofl(x, size):
    try:
        return int.from_bytes(struct.pack(FMT[size], x), "little")
    except (OverflowError, struct.error):
        return int.from_bytes(
            struct.pack(FMT[size], math.copysign(math.inf, x)), "little"
        )


def run(ops, seed, special):
    st = State(seed, special)
    parsed = [parse(o) for o in ops]
    i, steps = 0, 0
    while i < len(parsed):
        steps += 1
        if steps > 4000:
            st.events.append(("loop",))
            break
        out, mn, user, space, ins = parsed[i]
        i += 1
        try:
            r = step(st, out, mn, user, space, ins)
        except Stop:
            break
        except (ValueError, ZeroDivisionError, OverflowError, KeyError) as e:
            st.events.append(("error", mn, type(e).__name__))
            break
        if r is not None:  # relative branch within the instruction
            i = i - 1 + r
    regs = {
        k: st.mem[k] for k in st.written if not (k[0] == "register" and k[1] in special)
    }
    return regs, st.events


def step(st, out, mn, user, space, ins):
    R = [st.read(v) for v in ins] if mn not in ("LOAD", "STORE") else None
    osz = out[2] if out else 0
    s = ins[0][2] if ins else 0

    def put(v):
        st.write(out, v)

    if mn == "COPY":
        put(R[0])
    elif mn == "LOAD":
        addr = st.read(ins[0])
        put(st.readm(space, addr, osz))
    elif mn == "STORE":
        addr, val = st.read(ins[0]), st.read(ins[1])
        st.writem(space, addr, ins[1][2], val)
        st.events.append(("store", space, addr, ins[1][2], val))
    elif mn in ("BRANCH", "CBRANCH"):
        if mn == "CBRANCH" and not R[1]:
            return None
        if ins[0][0] == "const":
            return sx(ins[0][1], ins[0][2])
        st.events.append(("branch", ins[0][0], ins[0][1]))
        raise Stop
    elif mn in ("BRANCHIND", "RETURN", "CALLIND"):
        st.events.append((mn.lower(), R[0]))
        if mn != "CALLIND":
            raise Stop
    elif mn == "CALL":
        st.events.append(("call", ins[0][0], ins[0][1]))
    elif mn == "CALLOTHER":
        h = zlib.crc32(repr((user, R)).encode())
        st.events.append(("user", user, tuple(R)))
        if out:
            put(h * 0x9E3779B97F4A7C15)
    elif mn == "INT_ADD":
        put(R[0] + R[1])
    elif mn == "INT_SUB":
        put(R[0] - R[1])
    elif mn == "INT_MULT":
        put(R[0] * R[1])
    elif mn == "INT_DIV":
        put(R[0] // R[1] if R[1] else 0)
    elif mn == "INT_SDIV":
        a, b = sx(R[0], s), sx(ins and R[1], ins[1][2])
        put(int(a / b) if b else 0)
    elif mn == "INT_REM":
        put(R[0] % R[1] if R[1] else 0)
    elif mn == "INT_SREM":
        a, b = sx(R[0], s), sx(R[1], ins[1][2])
        put(int(math.fmod(a, b)) if b else 0)
    elif mn == "INT_AND":
        put(R[0] & R[1])
    elif mn == "INT_OR":
        put(R[0] | R[1])
    elif mn == "INT_XOR":
        put(R[0] ^ R[1])
    elif mn == "INT_NEGATE":
        put(~R[0])
    elif mn == "INT_2COMP":
        put(-R[0])
    elif mn == "INT_LEFT":
        put(R[0] << R[1] if R[1] < 8 * osz else 0)
    elif mn == "INT_RIGHT":
        put(R[0] >> R[1] if R[1] < 8 * s else 0)
    elif mn == "INT_SRIGHT":
        put(sx(R[0], s) >> min(R[1], 8 * s))
    elif mn == "INT_ZEXT":
        put(R[0])
    elif mn == "INT_SEXT":
        put(sx(R[0], s))
    elif mn == "INT_EQUAL":
        put(int(R[0] == R[1]))
    elif mn == "INT_NOTEQUAL":
        put(int(R[0] != R[1]))
    elif mn == "INT_LESS":
        put(int(R[0] < R[1]))
    elif mn == "INT_LESSEQUAL":
        put(int(R[0] <= R[1]))
    elif mn == "INT_SLESS":
        put(int(sx(R[0], s) < sx(R[1], s)))
    elif mn == "INT_SLESSEQUAL":
        put(int(sx(R[0], s) <= sx(R[1], s)))
    elif mn == "INT_CARRY":
        put(int(R[0] + R[1] >= 1 << (8 * s)))
    elif mn == "INT_SCARRY":
        v = sx(R[0], s) + sx(R[1], s)
        put(int(not -(1 << (8 * s - 1)) <= v < 1 << (8 * s - 1)))
    elif mn == "INT_SBORROW":
        v = sx(R[0], s) - sx(R[1], s)
        put(int(not -(1 << (8 * s - 1)) <= v < 1 << (8 * s - 1)))
    elif mn == "BOOL_NEGATE":
        put(int(not R[0]))
    elif mn == "BOOL_AND":
        put(int(bool(R[0]) and bool(R[1])))
    elif mn == "BOOL_OR":
        put(int(bool(R[0]) or bool(R[1])))
    elif mn == "BOOL_XOR":
        put(int(bool(R[0]) != bool(R[1])))
    elif mn == "SUBPIECE":
        put(R[0] >> (8 * R[1]))
    elif mn == "PIECE":
        put((R[0] << (8 * ins[1][2])) | R[1])
    elif mn == "POPCOUNT":
        put(bin(R[0]).count("1"))
    elif mn == "LZCOUNT":
        put(8 * s - R[0].bit_length())
    elif mn.startswith("FLOAT_") or mn in (
        "INT2FLOAT",
        "FLOAT2FLOAT",
        "TRUNC",
        "CEIL",
        "FLOOR",
        "ROUND",
    ):
        fstep(st, put, mn, R, ins, osz, s)
    else:
        raise KeyError(mn)
    return None


def fstep(st, put, mn, R, ins, osz, s):
    if mn == "INT2FLOAT":
        put(tofl(float(sx(R[0], s)), osz))
        return
    a = fl(R[0], s) if s in FMT else 0.0
    b = fl(R[1], ins[1][2]) if len(R) > 1 and ins[1][2] in FMT else 0.0
    if mn == "FLOAT_NAN":
        put(int(math.isnan(a)))
    elif mn in ("FLOAT_EQUAL", "FLOAT_NOTEQUAL", "FLOAT_LESS", "FLOAT_LESSEQUAL"):
        v = {
            "FLOAT_EQUAL": a == b,
            "FLOAT_NOTEQUAL": a != b,
            "FLOAT_LESS": a < b,
            "FLOAT_LESSEQUAL": a <= b,
        }[mn]
        put(int(v))
    elif mn == "TRUNC":
        put(0 if math.isnan(a) or math.isinf(a) else int(a))
    elif mn == "FLOAT2FLOAT":
        put(tofl(a, osz))
    else:
        f = {
            "FLOAT_ADD": lambda: a + b,
            "FLOAT_SUB": lambda: a - b,
            "FLOAT_MULT": lambda: a * b,
            "FLOAT_DIV": lambda: (
                a / b if b else math.copysign(math.inf, a) if a else math.nan
            ),
            "FLOAT_NEG": lambda: -a,
            "FLOAT_ABS": lambda: abs(a),
            "FLOAT_SQRT": lambda: math.sqrt(a) if a >= 0 else math.nan,
            "CEIL": lambda: float(math.ceil(a)) if math.isfinite(a) else a,
            "FLOOR": lambda: float(math.floor(a)) if math.isfinite(a) else a,
            "ROUND": lambda: float(round(a)) if math.isfinite(a) else a,
        }[mn]
        try:
            v = f()
        except (OverflowError, ValueError):
            v = math.nan
        put(tofl(v, osz))


def special_offsets(oplists):
    """Register byte offsets of RZ/URZ/PT/UPT, learnt from the names printed."""
    sp = {}
    for ops in oplists:
        for o in ops:
            for m in re.finditer(
                r"register\[0x([0-9a-f]+)\]:(\d+)\((RZ|URZ|PT|UPT)\)", o
            ):
                off, size, name = int(m.group(1), 16), int(m.group(2)), m.group(3)
                for i, b in enumerate(SPECIAL[name].to_bytes(size, "little")):
                    sp[off + i] = b
    return sp


def equivalent(a, b, special, seeds=8):
    """Same effect on `seeds` random states?  Returns (bool, first difference)."""
    if a == b:
        return True, None
    for k in range(seeds):
        ra, ea = run(a, k, special)
        rb, eb = run(b, k, special)
        if any(e[0] == "error" for e in ea + eb):
            return False, ("error", ea, eb)
        if ra != rb or ea != eb:
            keys = sorted(set(ra) | set(rb))
            d = [(x, ra.get(x), rb.get(x)) for x in keys if ra.get(x) != rb.get(x)][:6]
            return False, (d, ea[:4], eb[:4])
    return True, None


_EQ_SPECIAL: list = []


def _eq_init(special) -> None:
    _EQ_SPECIAL[:] = [special]


def _eq_one(pair):
    return equivalent(pair[0], pair[1], _EQ_SPECIAL[0])


def equivalent_many(pairs: list, special) -> list:
    """equivalent() for each (a, b), over PROBE_EQ_JOBS processes: the
    interpreter takes milliseconds a word, and a check covers up to a few
    hundred thousand words."""
    jobs = int(os.environ.get("PROBE_EQ_JOBS", "16"))
    if jobs <= 1 or len(pairs) < 2000:
        return [equivalent(a, b, special) for a, b in pairs]
    import multiprocessing as mp

    with mp.get_context("fork").Pool(jobs, _eq_init, (special,)) as pool:
        return pool.map(_eq_one, pairs, chunksize=256)


def pcode(lang: str, arch: int, words: list[int], chunk: int = 6000) -> list:
    """(rendering, [operation, ...]) per word.  The chunks run as concurrent
    Ghidra processes, PROBE_GHIDRA_JOBS at a time (default 4)."""
    from concurrent.futures import ThreadPoolExecutor

    def one(ws):
        b, addrs = nv._layout(arch, ws)
        with tempfile.TemporaryDirectory(dir=nv.TMP) as d:
            p = Path(d) / "w.bin"
            p.write_bytes(b)
            out, af = Path(d) / "o.txt", Path(d) / "a.txt"
            af.write_text("\n".join(map(str, addrs)))
            cmd = [
                str(ghd.GHIDRA / "support" / "analyzeHeadless"),
                d,
                "p",
                "-import",
                str(p),
                "-processor",
                lang,
                "-loader",
                "BinaryLoader",
                "-noanalysis",
                "-scriptPath",
                str(ghd.SCRIPTS),
                "-postScript",
                "PcodeAt.java",
                str(af),
                str(out),
                "-deleteProject",
            ]
            r = ghd.headless(cmd, d, out)
            if not out.exists():
                raise RuntimeError((r.stdout + r.stderr)[-6000:])
            res = []
            for ln in out.read_text().splitlines():
                parts = ln.split("\t", 1)[1].split("\u0001")
                res.append((parts[0], parts[1:]))
            return res

    chunks = [words[i : i + chunk] for i in range(0, len(words), chunk)]
    jobs = int(os.environ.get("PROBE_GHIDRA_JOBS", "4"))
    with ThreadPoolExecutor(max(1, min(jobs, len(chunks)))) as ex:
        return [r for part in ex.map(one, chunks) for r in part]


def is_generic(ops) -> bool:
    """Generic semantics call a per-mnemonic user operation named sass_*."""
    return any(re.search(r"CALLOTHER sass_", o) for o in ops)
