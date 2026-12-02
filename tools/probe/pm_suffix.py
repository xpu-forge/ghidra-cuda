"""Print the bits 102-103 hint instead of refusing it.

usage: python3 pm_suffix.py FILE.sinc [FILE.sinc ...]     (rewrites in place)

nvdisasm accepts any value of bits 102-103 and prints a non-zero one after
the operands as ?PM1, ?PM2 or ?PM3.  A generated root constructor that pins
the field (`pf_102_103=0`) gets the field's display table (`bwi_pm`) in its
pattern instead, appended to the end of its display.
"""

import re
import sys

ROOT = re.compile(r'(?:^|(?<=\} )):(?P<disp>"[^{}]*?)\bis\b(?P<pat>[^{}]*?)(?=\{)')

for fn in sys.argv[1:]:
    lines = open(fn).read().split("\n")
    n = 0
    for i, ln in enumerate(lines):
        if "pf_102_103=0" not in ln or ':"' not in ln:
            continue

        def fix(m):
            global n
            pat = m.group("pat")
            if not re.search(r"\bpf_102_103=0\b", pat) or "bwi_pm" in pat:
                return m.group(0)
            n += 1
            disp = m.group("disp").rstrip() + "^bwi_pm "
            pat = re.sub(r"\bpf_102_103=0\b", "bwi_pm", pat)
            return ":" + disp + "is" + pat

        lines[i] = ROOT.sub(fix, ln)
    open(fn, "w").write("\n".join(lines))
    print(fn, n, "root constructors print the hint")
