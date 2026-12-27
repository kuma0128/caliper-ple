"""Run two frozen structural checks on the same exported files, offline."""
import csv
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


ROOT = Path(__file__).resolve().parents[1]
REFERENCE = "640e54594a43bc70b3db8e8c3171a17171565c7a"


def compare():
    artifacts = ROOT / "artifacts"
    meta = json.loads((artifacts / "manifest.json").read_bytes())["tasks"]
    omitted = {"T01", "T22", "T23", "T28"}
    with (ROOT / "study" / "trials.csv").open(encoding="utf-8", newline="") as f:
        rows = sorted((r for r in csv.DictReader(f) if r["arm"] == "G0" and r["task"] not in omitted),
                      key=lambda row: row["task"])
    assert len(rows) == len(meta) == 25
    with TemporaryDirectory() as d:
        old = Path(d) / "earlier.py"
        old.write_bytes(subprocess.check_output(
            ["git", "show", REFERENCE + ":evidence.py"], cwd=ROOT))
        scripts = [old, ROOT / "evidence.py"]
        changes = Counter()
        for t, row in zip(sorted(meta), rows):
            if row["grade"] == "rubric":
                continue
            assert abs(meta[t]["reward"] - float(row["reward"])) < 1e-5
            folder = artifacts / t / "files"
            files = sorted(p for p in folder.rglob("*") if p.is_file())
            assert files and len(files) == int(row["files"])
            assert all(not p.is_symlink() and artifacts in p.resolve().parents for p in files)
            result = []
            for script in scripts:
                # The probes read files as data. Neither invokes an exported program.
                proc = subprocess.run([sys.executable, "-I", str(script), *map(str, files)],
                                      cwd=d, capture_output=True, check=True, timeout=30)
                checks = json.loads(proc.stdout)
                assert len(checks) == len(files)
                labels = {v["check"] for v in checks}
                assert labels <= {"structure", "inspect", "failed", "partial"}
                result.append(next(k for k in ("failed", "inspect", "partial", "structure") if k in labels))
            changes[tuple(result)] += 1
            print(row["task"], *result, "positive", float(row["reward"]) > 0)
        assert sum(changes.values()) == 15
        print("Earlier and current checks", dict(changes))


if __name__ == "__main__":
    compare()
