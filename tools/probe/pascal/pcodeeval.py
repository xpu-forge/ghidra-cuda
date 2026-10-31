"""Run p-code (as ghidra_scripts/PcodeAt.java prints it) on random machine
states, so two constructors' semantics are compared by what they do, not by
how their bodies are written.

Registers start random (RZ/URZ read 0, PT/UPT read 1), loads return a hash of
space, address and size, user operations a hash of their name and inputs.
Two bodies agree when every register byte either writes, every store and the
control-flow outcome are the same on each trial."""

import hashlib
import math
import re
import struct


def MASK(n):
    return (1 << (8 * n)) - 1


def parse_vn(t):
    if t == "-":
        return None
    m = re.match(r"^(.*):(\d+)$", t)
    body, size = m.group(1), int(m.group(2))
    if body.startswith("#"):
        return ("const", int(body[1:], 16), size)
    if body.startswith("%"):
        name, off = body[1:].rsplit("@", 1)
        return ("reg", int(off, 16), size, name)
    if body.startswith("u"):
        return ("uniq", int(body[1:]), size)
    m2 = re.match(r"^(\w+)\[([0-9a-f]+)\]$", body)
    return ("addr", m2.group(1), int(m2.group(2), 16), size)


def parse(pc):
    ops = []
    for part in pc.split(" ; ")[1:]:
        part = part.strip()
        out = None
        if " = " in part:
            o, part = part.split(" = ", 1)
            out = parse_vn(o)
        toks = part.split()
        mn, args = toks[0], toks[1:]
        ins = []
        for i, a in enumerate(args):
            if i == 0 and mn in ("CALLOTHER", "LOAD", "STORE"):
                ins.append(("name", a))
            else:
                ins.append(parse_vn(a))
        ops.append((out, mn, ins))
    return ops


def h(*xs):
    return int.from_bytes(
        hashlib.blake2b(repr(xs).encode(), digest_size=16).digest(), "little"
    )


def f2b(x, n):
    fmt = {2: "<e", 4: "<f", 8: "<d"}[n]
    try:
        return int.from_bytes(struct.pack(fmt, x), "little")
    except (OverflowError, struct.error):
        return int.from_bytes(struct.pack(fmt, math.copysign(math.inf, x)), "little")


def b2f(v, n):
    fmt = {2: "<e", 4: "<f", 8: "<d"}[n]
    return struct.unpack(fmt, (v & MASK(n)).to_bytes(n, "little"))[0]


def sx(v, n):
    v &= MASK(n)
    return v - (1 << (8 * n)) if v >> (8 * n - 1) else v


class State:
    def __init__(self, seed, zero_regs):
        self.seed = seed
        self.regs = {}  # byte offset -> byte
        self.zero = zero_regs  # offsets of RZ-like registers (read 0) / PT (read 1)
        self.written = set()
        self.stores = []
        self.flow = None

    def rbyte(self, off):
        if off not in self.regs:
            self.regs[off] = h("r", self.seed, off) & 0xFF
        return self.regs[off]

    def rget(self, off, size, name=""):
        if name in ("RZ", "URZ"):
            return 0
        if name in ("PT", "UPT"):
            return 1
        if (
            size == 1
            and name.startswith(("P", "UP"))
            and name[1:].lstrip("P").isdigit()
        ):
            return self.rbyte(off) & 1
        return int.from_bytes(bytes(self.rbyte(off + i) for i in range(size)), "little")

    def rset(self, off, size, v, name=""):
        if name in ("RZ", "URZ", "PT", "UPT"):
            return
        for i in range(size):
            self.regs[off + i] = (v >> (8 * i)) & 0xFF
            self.written.add(off + i)


def run(ops, seed, fall, zero=()):
    st = State(seed, zero)
    uq = {}

    def get(vn):
        k = vn[0]
        if k == "const":
            return vn[1] & MASK(vn[2])
        if k == "reg":
            return st.rget(vn[1], vn[2], vn[3])
        if k == "uniq":
            return uq.get(vn[1], 0) & MASK(vn[2])
        return vn[2]  # code address as a value

    def put(vn, v):
        v &= MASK(vn[-1] if vn[0] != "reg" else vn[2])
        if vn[0] == "reg":
            st.rset(vn[1], vn[2], v, vn[3])
        elif vn[0] == "uniq":
            uq[vn[1]] = v & MASK(vn[2])

    def size(vn):
        return vn[2] if vn[0] in ("const", "uniq", "reg") else vn[3]

    i, steps = 0, 0
    while i < len(ops):
        steps += 1
        if steps > 2000:
            st.flow = ("loop",)
            break
        out, mn, ins = ops[i]
        i += 1
        a = [get(x) if x is not None and x[0] != "name" else x for x in ins]
        n = size(out) if out else 0
        if mn == "COPY":
            put(out, a[0])
        elif mn == "LOAD":
            sp = ins[0][1]
            put(out, h("m", st.seed, sp, a[1], n) & MASK(n))
        elif mn == "STORE":
            st.stores.append((ins[0][1], a[1], size(ins[2]), a[2]))
        elif mn in ("BRANCH", "CBRANCH"):
            if mn == "CBRANCH" and not (a[1] & 1):
                continue
            tgt = ins[0]
            if tgt[0] == "const":
                i = i - 1 + sx(tgt[1], tgt[2])
                continue
            st.flow = ("fall",) if tgt[2] == fall else ("goto", tgt[2])
            break
        elif mn == "BRANCHIND":
            st.flow = ("goto*", a[0])
            break
        elif mn == "CALL":
            st.flow = ("call", ins[0][2])
        elif mn == "CALLIND":
            st.flow = ("call*", a[0])
        elif mn == "RETURN":
            st.flow = ("ret",)
            break
        elif mn == "CALLOTHER":
            r = h("op", ins[0][1], tuple(a[1:]))
            if out:
                put(out, r)
            else:
                st.stores.append(("op", ins[0][1], tuple(a[1:])))
        else:
            sz = size(ins[0])
            x = a[0]
            y = a[1] if len(a) > 1 else 0
            m = MASK(sz)
            if mn == "INT_ADD":
                r = x + y
            elif mn == "INT_SUB":
                r = x - y
            elif mn == "INT_MULT":
                r = x * y
            elif mn == "INT_DIV":
                r = x // y if y else 0
            elif mn == "INT_REM":
                r = x % y if y else 0
            elif mn == "INT_SDIV":
                r = int(sx(x, sz) / sx(y, sz)) if y else 0
            elif mn == "INT_SREM":
                r = int(math.fmod(sx(x, sz), sx(y, sz))) if y else 0
            elif mn == "INT_AND":
                r = x & y
            elif mn == "INT_OR":
                r = x | y
            elif mn == "INT_XOR":
                r = x ^ y
            elif mn == "INT_LEFT":
                r = x << y if y < 8 * sz else 0
            elif mn == "INT_RIGHT":
                r = x >> y if y < 8 * sz else 0
            elif mn == "INT_SRIGHT":
                r = sx(x, sz) >> min(y, 8 * sz)
            elif mn == "INT_NEGATE":
                r = ~x
            elif mn == "INT_2COMP":
                r = -x
            elif mn == "INT_EQUAL":
                r = int(x == y)
            elif mn == "INT_NOTEQUAL":
                r = int(x != y)
            elif mn == "INT_LESS":
                r = int(x < y)
            elif mn == "INT_LESSEQUAL":
                r = int(x <= y)
            elif mn == "INT_SLESS":
                r = int(sx(x, sz) < sx(y, sz))
            elif mn == "INT_SLESSEQUAL":
                r = int(sx(x, sz) <= sx(y, sz))
            elif mn == "INT_ZEXT":
                r = x
            elif mn == "INT_SEXT":
                r = sx(x, sz)
            elif mn == "INT_CARRY":
                r = int(x + y > m)
            elif mn == "INT_SCARRY":
                s = sx(x, sz) + sx(y, sz)
                r = int(s != sx(s, sz))
            elif mn == "INT_SBORROW":
                s = sx(x, sz) - sx(y, sz)
                r = int(s != sx(s, sz))
            elif mn == "BOOL_NEGATE":
                r = int(not (x & 1))
            elif mn == "BOOL_AND":
                r = (x & y) & 1
            elif mn == "BOOL_OR":
                r = (x | y) & 1
            elif mn == "BOOL_XOR":
                r = (x ^ y) & 1
            elif mn == "POPCOUNT":
                r = bin(x).count("1")
            elif mn == "LZCOUNT":
                r = 8 * sz - x.bit_length()
            elif mn == "PIECE":
                r = (x << (8 * size(ins[1]))) | y
            elif mn == "SUBPIECE":
                r = x >> (8 * y)
            elif mn.startswith("FLOAT_") or mn in ("INT2FLOAT", "FLOAT2FLOAT", "TRUNC"):
                r = fop(mn, ins, a, n, size)
            else:
                raise ValueError(mn)
            put(out, r)
    if st.flow is None:
        st.flow = ("fall",)
    return st, tuple(st.stores), st.flow


def fop(mn, ins, a, n, size):
    sz = size(ins[0])
    if mn == "INT2FLOAT":
        return f2b(float(sx(a[0], sz)), n)
    if mn == "FLOAT2FLOAT":
        return f2b(b2f(a[0], sz), n)
    x = b2f(a[0], sz)
    y = b2f(a[1], size(ins[1])) if len(a) > 1 else 0.0
    if mn == "TRUNC" or mn == "FLOAT_TRUNC":
        if math.isnan(x) or math.isinf(x):
            return 0
        return int(x) if mn == "TRUNC" else f2b(float(int(x)), n)
    try:
        r = {
            "FLOAT_ADD": lambda: x + y,
            "FLOAT_SUB": lambda: x - y,
            "FLOAT_MULT": lambda: x * y,
            "FLOAT_DIV": lambda: (
                x / y if y else math.copysign(math.inf, x) if x else math.nan
            ),
            "FLOAT_NEG": lambda: -x,
            "FLOAT_ABS": lambda: abs(x),
            "FLOAT_SQRT": lambda: math.sqrt(x) if x >= 0 else math.nan,
            "FLOAT_CEIL": lambda: float(math.ceil(x)) if math.isfinite(x) else x,
            "FLOAT_FLOOR": lambda: float(math.floor(x)) if math.isfinite(x) else x,
            "FLOAT_ROUND": lambda: float(round(x)) if math.isfinite(x) else x,
        }.get(mn)
        if r is not None:
            return f2b(r(), n)
    except (OverflowError, ValueError):
        return f2b(math.nan, n)
    cmp = {
        "FLOAT_EQUAL": lambda: x == y,
        "FLOAT_NOTEQUAL": lambda: x != y,
        "FLOAT_LESS": lambda: x < y,
        "FLOAT_LESSEQUAL": lambda: x <= y,
        "FLOAT_NAN": lambda: math.isnan(x),
    }.get(mn)
    if cmp is not None:
        return int(cmp())
    raise ValueError(mn)


def equivalent(pa, pb, fall, trials=12):
    """None if both run alike on `trials` random states, else a description."""
    oa, ob = parse(pa), parse(pb)
    for s in range(trials):
        try:
            ra = run(oa, s, fall)
        except Exception as e:  # noqa
            return f"installed fails: {e!r}"
        try:
            rb = run(ob, s, fall)
        except Exception as e:  # noqa
            return f"ref fails: {e!r}"
        sa, sb = ra[0], rb[0]
        diffr = sorted(o for o in sa.written | sb.written if sa.rbyte(o) != sb.rbyte(o))
        if diffr or ra[1] != rb[1] or ra[2] != rb[2]:
            return (
                f"trial {s}: regs differ at {[hex(o) for o in diffr[:8]]}; "
                f"stores {ra[1] != rb[1]}; flow {ra[2]} vs {rb[2]}"
            )
    return None
