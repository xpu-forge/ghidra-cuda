"""Copies of hand-written roots, one per load width, on generated forms that
span every width.

The build gives a generated form a copy of a hand-written root's body only
where that root renders all of the form's words it decodes; for LDC with a
zero source register and LDG.E with a descriptor that leaves the copies pinned
to a few register values.  Each width's hand-written root is exact for its own
width, so install.py adds one copy per width over the root's whole pattern,
from the rules below.  The random-word p-code check (pcode_check on words of
the probed forms) is what accepts them; a rule whose form is not found fails
the install rather than being skipped.
"""

from __future__ import annotations

import re
from pathlib import Path

LDC_BODY = {
    0: ("rd", "rd = zext(*[constmem]:1 ldc_src);"),
    1: ("rd", "rd = sext(*[constmem]:1 ldc_src);"),
    2: ("rd", "rd = zext(*[constmem]:2 ldc_src);"),
    3: ("rd", "rd = sext(*[constmem]:2 ldc_src);"),
    4: ("rd", "rd = *[constmem]:4 ldc_src;"),
    5: ("rd64", "rd64 = *[constmem]:8 ldc_src;"),
}
LDG_BODY = {
    4: ("rd", "rd = *[global]:4 g_addr;"),
    0: ("rd", "rd = zext(*[global]:1 g_addr);"),
    1: ("rd", "rd = sext(*[global]:1 g_addr);"),
    2: ("rd", "rd = zext(*[global]:2 g_addr);"),
    3: ("rd", "rd = sext(*[global]:2 g_addr);"),
    5: ("rd64", "rd64 = *[global]:8 g_addr;"),
    6: ("rd128", "rd128 = *[global]:16 g_addr;"),
}

RULES = {
    90: [
        {
            # LDC Rd, c[bank][offset] with a zero source register: a copy
            # per width, and one per width for offset 0 (printed [RZ])
            "comment": "# LDC R8, c[0x0][RZ]",
            "form": ':"LDC"^pt_afc362774a^pt_1a2ea0531f pt_5be6811683,pt_cf3c943fb3'
            " is pred_exec & pf_0_11=2946 & pf_24_31=255 & pf_91_91=0"
            " & pt_1a2ea0531f & pt_5be6811683 & pt_afc362774a & pt_cf3c943fb3",
            "pin": "pf_73_75",
            "root": "op_full=0xB82 & mem_width={w} & ldc_mode=0 & {r} & ldc_src",
            "bodies": LDC_BODY,
            "zero": r'^(:"LDC"\^(?:"\.(?:[US](?:8|16)|64)"\^)?pt_1a2ea0531f'
            r" pt_5be6811683,pt_7222b000dd is pred_exec & pf_0_11=2946"
            r" & pf_24_31=255 & pf_38_53=0 & pf_73_75={w} & pf_91_91=0"
            r" & pt_1a2ea0531f & pt_5be6811683 & pt_7222b000dd)(?: & ldc_src)? \{{",
            "place": "after_form",
            # a folded build leaves the zero-register child to its parent,
            # which already has ldc_src
            "alt": {
                "comment": "# LDC R8, c[0x0][R16]",
                "form": ':"LDC"^pt_afc362774a^pt_1a2ea0531f pt_5be6811683,pt_3361edb4ae'
                " is pred_exec & pf_0_11=2946 & pf_91_91=0 & pt_1a2ea0531f"
                " & pt_3361edb4ae & pt_5be6811683 & pt_afc362774a & ldc_src",
                "root": "op_full=0xB82 & mem_width={w} & ldc_mode=0 & {r}",
            },
        },
        {
            # LDG.E Rd, desc[URx][Ra.64]: a copy per width, after the form's
            # other copies
            "comment": "# LDG.E R8, desc[UR8][R16.64]",
            "form": ':"LDG"^"."^pt_6350198140^pt_988b607329^pt_fefee89b1c'
            "^pt_58c0806781^pt_a01d01ae8b pt_5be6811683,pt_d4ed4859de"
            " is pred_exec & pf_0_11=2433 & pf_64_67=0 & pf_76_76=1"
            " & pf_81_83=7 & pf_90_91=3 & pt_58c0806781 & pt_5be6811683"
            " & pt_6350198140 & pt_988b607329 & pt_a01d01ae8b & pt_d4ed4859de"
            " & pt_fefee89b1c",
            "pin": None,
            "root": "mem_evd & mem_ltcd & mem_psd & g_pdout & op_full=0x981"
            " & mem_width={w} & mem_e=1 & mem_a64=3 & {r} & g_addr & r2m_seml",
            "bodies": LDG_BODY,
            "skip_if_pinned": "pf_73_75",
            "place": "after_copies",
            # the descriptor address in a table of its own
            "alt": {
                "form": ':"LDG"^"."^pt_6350198140^pt_988b607329^pt_fefee89b1c'
                "^pt_58c0806781^pt_a01d01ae8b pt_5be6811683,pt_0c8b591969"
                " is pred_exec & pf_0_11=2433 & pf_64_67=0 & pf_76_76=1"
                " & pf_81_83=7 & pf_90_91=3 & pt_0c8b591969 & pt_58c0806781"
                " & pt_5be6811683 & pt_6350198140 & pt_988b607329 & pt_a01d01ae8b"
                " & pt_fefee89b1c",
            },
        },
    ],
}


def _block(comment: str, head: str, body: str) -> str:
    return f"{comment}\n{head} {{ build pred_exec;\n\n    {body}\n }}"


def _apply(s: str, rule: dict) -> str:
    form = rule["form"]
    if form + " {" not in s:
        raise ValueError("form not found")
    blocks = []
    for w, (r, body) in rule["bodies"].items():
        root = "(" + rule["root"].format(w=w, r=r) + ")"
        pin = rule.get("skip_if_pinned")
        if pin and f"{form} & {pin}={w} & {root} {{" in s:
            continue  # the build already gave this width its copy
        head = (
            f"{form} & {rule['pin']}={w} & {root}"
            if rule["pin"]
            else f"{form} & {root}"
        )
        if head + " {" in s or f"{form} & {root} {{" in s:
            continue  # the build already made this copy, pinned or not
        blocks.append(_block(rule["comment"], head, body))
        if rule.get("zero"):
            # the offset-0 alias child gets its own copy where the build made
            # one; a build without it (its words go to the form) needs none
            m = re.search(rule["zero"].format(w=w), s, re.M)
            if m is not None and f"{m.group(1)} & {root} {{" not in s:
                blocks.append(_block(rule["comment"], f"{m.group(1)} & {root}", body))
    if not blocks:
        return s
    # after the form's constructor, or after the last constructor of the
    # form (the form and its copies); a body may hold blank lines
    k = s.index(form + " {") if rule["place"] == "after_form" else s.rindex(form)
    eol = s.index("\n", k)
    at = eol if s[k:eol].rstrip().endswith("}") else s.index("\n }", k) + 3
    return s[:at] + "\n\n" + "\n\n".join(blocks) + s[at:]


def apply(dst: Path, arch: int) -> int:
    """Add the width copies to the installed parts of sm_<arch>; returns how
    many rules were applied."""
    n = 0
    parts = sorted(dst.glob(f"sass_gen_sm{arch}_part*.sinc"))
    for rule0 in RULES.get(arch, []):
        alt = {**rule0, **rule0["alt"], "zero": None} if "alt" in rule0 else None
        for p in parts:
            s = p.read_text()
            rule = next((r for r in (rule0, alt) if r and r["form"] + " {" in s), None)
            if rule:
                p.write_text(_apply(s, rule))
                n += 1
                break
        else:
            raise SystemExit(
                f"sm_{arch}: width-copy form not found: {rule0['comment']}"
            )
    return n
