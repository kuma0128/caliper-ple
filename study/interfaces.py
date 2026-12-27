"""Describe structure only. Never import or run a generated solution."""
import ast
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "artifacts"
BLOBS = {
    "550df8c07fec29cfb9a8377036641300973c1757": "T05",
    "f77305a0ecb89020deb6080d4411d06bd0132daa": "T06",
}


def describe(path, expected):
    assert not path.is_symlink() and ROOT in path.resolve().parents
    raw = path.read_bytes()
    actual = hashlib.sha1(b"blob %d\0" % len(raw) + raw).hexdigest()
    assert actual == expected
    compile(raw, "<delivered>", "exec")
    tree = ast.parse(raw)
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    # Choose the longest top-level function in each of these two small files.
    f = max(functions, key=lambda n: n.end_lineno - n.lineno)
    body = list(ast.walk(f))
    calls = [n for n in body if isinstance(n, ast.Call)]
    writes = [n.lineno for n in calls
              if isinstance(n.func, ast.Attribute) and n.func.attr == "write"]
    returns = sum(isinstance(n, ast.Return) for n in body)
    loops = sum(isinstance(n, (ast.For, ast.While)) for n in body)
    print(BLOBS[expected], "bytes", len(raw), "function", f.lineno, "to", f.end_lineno,
          "loops", loops, "last call", max(n.lineno for n in calls),
          "last statement", type(f.body[-1]).__name__, "returns", returns,
          "write calls at", writes)


def main():
    tasks = json.loads((ROOT / "manifest.json").read_bytes())["tasks"]
    seen = set()
    for task, export in tasks.items():
        for name, blob in export["files"].items():
            if blob not in BLOBS:
                continue
            found = [f for f in (ROOT / task / "files").rglob("*.py")
                     if f.as_posix().endswith(name.lstrip("/"))]
            assert len(found) == 1
            describe(found[0], blob)
            seen.add(blob)
    assert seen == set(BLOBS), "This example uses the Gemma baseline export"


if __name__ == "__main__":
    main()
