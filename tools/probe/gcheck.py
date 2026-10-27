"""Compare a Ghidra language with nvdisasm on sampled words of given forms."""

import re
import sys

sys.path.insert(0, ".")
import ghd  # noqa: E402
import model  # noqa: E402
import nv  # noqa: E402


def norm(t):
    t = model.strip_guard(t).strip().rstrip(";")
    t = re.sub(r"0x0*([0-9a-fA-F])", lambda m: "0x" + m.group(1).lower(), t)
    return re.sub(r"\s+", "", t)


FLOAT_TOK = re.compile(r"[+-]?(?:\d+\.\d*(?:e[+-]?\d+)?|\d+e[+-]?\d+|INF|QNAN|NAN)|\d+")


def float_equiv(nv_text, gh_text):
    """nvdisasm prints IEEE immediates as decimals; SLEIGH can only show
    their bit pattern in hex.  Equal if every differing token pair is a
    float and a hex word encoding exactly that float (f16/f32/f64)."""
    import math
    import struct

    a = re.findall(r"[^,\s\[\]]+", model.strip_guard(nv_text).replace(" ", ""))
    b = re.findall(r"[^,\s\[\]]+", model.strip_guard(gh_text).replace(" ", ""))
    if len(a) != len(b):
        return False
    for x, y in zip(a, b):
        if norm(x) == norm(y):
            continue
        # a modifier printed after the immediate (.NEG, .ABS, .H1) on both
        sx = re.search(r"((?:\.[A-Z][A-Z0-9]*)+)$", x)
        if sx and y.endswith(sx.group(1)):
            x, y = x[: -len(sx.group(1))], y[: -len(sx.group(1))]
        m = re.match(r"^(-?\|?-?)?0x([0-9a-f]+)(\|?)$", y)
        if not m:
            return False
        bits = int(m.group(2), 16)
        pats = [bits]
        if "-" in (m.group(1) or ""):
            # a 64-bit pattern with its top bit set prints as a negative
            # number: the pattern is its two's complement
            pats.append((1 << 64) - bits)
        cands = []
        for pb in pats:
            for fmt, nbits in (("<e", 16), ("<f", 32), ("<d", 64)):
                if 0 <= pb < (1 << nbits):
                    v = struct.unpack(fmt, pb.to_bytes(nbits // 8, "little"))[0]
                    cands.append(v)
        xs = x.lstrip("-|").rstrip("|")
        try:
            if "QNAN" in xs or "NAN" in xs:
                ok = any(isinstance(c, float) and math.isnan(c) for c in cands)
            elif "INF" in xs:
                ok = any(math.isinf(c) for c in cands)
            else:
                f = float(xs.lstrip("+"))
                ok = any(c == f or c == -f for c in cands)
        except ValueError:
            return False
        if not ok:
            return False
    return True


def check(lang, arch, words):
    nvr = nv.decode_raw(arch, words)
    gr = ghd.disasm(lang, arch, words)
    rows = []
    for w, (k, t), g in zip(words, nvr, gr):
        nops = None
        if "\u0001" in g:
            g, nops = g.rsplit("\u0001", 1)
            nops = int(nops)
        if k != "ok" or "INVALID" in t:
            continue
        none = g.startswith("<none>") or g.upper().startswith("UNKNOWN")
        v = (
            "none"
            if none
            else (
                "exact"
                if norm(g) == norm(t)
                else ("exact_float_as_bits" if float_equiv(t, g) else "diff")
            )
        )
        if v == "exact" and nops is not None and nops != len(model.split_operands(t)):
            v = "exact_text_operand_count_differs"

        rows.append((w, t, g, v))
    return rows
