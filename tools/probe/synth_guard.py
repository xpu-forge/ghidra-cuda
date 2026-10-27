"""Guard hand-written roots that the merged grammar shadows.

  python3 synth_guard.py <repo> <arch> [<other installed arch> ...]

Runs the grammar self-test (tests/test_synth_grammars.py) for sm_<arch>
against the Ghidra at $GHIDRA_TEST.  Every hand-written root constructor the
test reports as not decoding its own canonical word (another constructor
takes it) is recorded in $PROBE_WORK/guard_sm<arch>.txt as file:line of the
pristine copy, and install.py is re-run for all the given arches; repeat
until the test passes.  The test Ghidra's extension is refreshed from the
repository each round (data/languages only) and the language recompiled.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
import install  # noqa: E402


def pristine_line(hw: str, installed: list[str], ln: int, op: str) -> int | None:
    """Line of the same root constructor in the pristine hand-written file:
    the first root at or after the reported line (the report can point a few
    lines above the header) whose pattern names the reported opcode."""
    i = None
    for k in range(max(ln - 3, 0), min(ln + 40, len(installed))):
        x = installed[k]
        if x.startswith(":") and (not op or f"op_full={op}".lower() in x.lower()):
            i = k
            break
    if i is None:
        return None
    head = installed[i]
    nth = sum(1 for x in installed[:i] if x == head)
    orig = (install.L / hw).read_text().splitlines()
    hits = [k for k, x in enumerate(orig) if x == head]
    return hits[nth] + 1 if nth < len(hits) else None


def main(repo: Path, archs: list[int]) -> None:
    arch = archs[0]
    gt = Path(os.environ["GHIDRA_TEST"])
    ext = gt / "Ghidra" / "Extensions" / "ghidra-cuda" / "data" / "languages"
    guard = config.WORK / f"guard_sm{arch}.txt"
    for it in range(12):
        install.main(repo, archs)
        langs = repo / "data" / "languages"
        for f in langs.iterdir():
            if f.suffix in (".sinc", ".slaspec", ".ldefs", ".pspec", ".cspec"):
                shutil.copy(f, ext / f.name)
        subprocess.run(
            [str(gt / "support" / "sleigh"), f"sass_sm{arch}.slaspec"],
            cwd=ext,
            capture_output=True,
        )
        res = repo / "build" / "synth" / f"sm_{arch}_result.json"
        res.unlink(missing_ok=True)
        subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "tests/test_synth_grammars.py",
                "-q",
                "-p",
                "no:cacheprovider",
                "-k",
                f"sm_{arch}",
            ],
            cwd=repo,
            env=dict(os.environ, GHIDRA_INSTALL_DIR=str(gt)),
            capture_output=True,
        )
        if not res.exists():
            raise SystemExit(f"the self-test wrote no result for sm_{arch}")
        fails = json.loads(res.read_text()).get("failures", [])
        new = []
        for x in fails:
            if "(" not in x or ".sinc:" not in x:
                continue
            hw, ln = x.rsplit("(", 1)[1].rstrip(")").split(":")
            if hw.startswith("sass_gen_"):
                continue
            op = re.search(r"op=(0x[0-9A-Fa-f]+)", x)
            pl = pristine_line(
                hw,
                (langs / hw).read_text().splitlines(),
                int(ln),
                op.group(1) if op else "",
            )
            if pl is not None:
                new.append(f"{hw}:{pl}")
        old = set(guard.read_text().split()) if guard.exists() else set()
        add = sorted(set(new) - old)
        print(
            f"round {it + 1}: {len(fails)} constructors fail; {len(add)} roots to guard"
        )
        if not add:
            return
        guard.write_text("\n".join(sorted(old | set(add))) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), [int(a) for a in sys.argv[2:]])
