"""Reproduce the switch decision under three software configurations.

Run on Linux with this repository checked out and its published history
available. Only our first revision and the current working copy are used.
The 42 inputs are fictional. No generated deliverable is executed.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

SOURCE = Path(__file__).resolve().parents[1]
Q1 = "745a6c501ba34213de740dc64f21d7fa54e685e2"
FIXED = "62e62615fcb2b4b89fff8040c810df2a98242710117ba20eaf15944c1e9bcd9c"


def git(*args):
    return subprocess.check_output(["git", "--no-replace-objects", "-C", str(SOURCE), *args])


def old_tree(out):
    for entry in git("ls-tree", "--name-only", Q1).decode().splitlines():
        assert Path(entry).name == entry
        if entry.endswith(".py") or entry in {"submission.yaml", "requirements.txt"}:
            (out / entry).write_bytes(git("show", Q1 + ":" + entry))


def run(version):
    with TemporaryDirectory(prefix="caliper-study-") as tmp:
        folder = Path(tmp)
        if version == "current":
            for path in [*SOURCE.glob("*.py"), SOURCE / "submission.yaml", SOURCE / "requirements.txt"]:
                shutil.copyfile(path, folder / path.name)
        else:
            old_tree(folder)
            if version == "probe":
                shutil.copyfile(SOURCE / "evidence.py", folder / "evidence.py")
        (folder / "checks").mkdir()
        for f in ["contract.py", "origin_check.py", "specimens.py", "handoff_check.py"]:
            shutil.copyfile(SOURCE / "checks" / f, folder / "checks" / f)
        digest = hashlib.sha256((folder / "checks" / "specimens.py").read_bytes()).hexdigest()
        assert digest == FIXED, "The synthetic cases have changed"
        env = {k: os.environ[k] for k in ("HOME", "LANG", "PATH") if k in os.environ}
        cmd = [sys.executable, "-B", "checks/handoff_check.py"]
        raw = subprocess.check_output(cmd, cwd=folder, env=env, text=True, timeout=180)
        return json.loads(raw.splitlines()[-1])


def main():
    a, b, c = (run(t) for t in ("reference", "probe", "current"))
    for title, data in zip(["Q1", "Q1 + probe", "Current"], [a, b, c]):
        n = data["counts"]
        assert n["unfinished"] == n["usable"] == 21
        print(f"{title:<11}  sent to review    unfinished {n['unfinished_sent_to_review']}/21"
              f"    usable {n['usable_sent_to_review']}/21")
    for title, u, v in [("Q1 vs probe", a, b), ("probe vs current", b, c)]:
        x, y = u["decisions"], v["decisions"]
        assert x.keys() == y.keys() and len(x) == 42
        print(title, "newly kept build", [k for k in x if x[k] > y[k]],
              "newly freed build", [k for k in x if x[k] < y[k]])


if __name__ == "__main__":
    main()
