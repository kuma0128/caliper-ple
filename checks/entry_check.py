"""Offline inspection checks. Generated examples never run or import."""
from pathlib import Path
import ast
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from evidence import probe


def program(body, guard="if __name__ == '__main__':", entry="emit", before=""):
    return (f"{before}def {entry}():\n" +
            "\n".join("    " + line for line in body.splitlines()) +
            f"\n{guard}\n    {entry}()\n")


def run(base):
    src = base / "output.py"
    marker = base / "executed"
    cases = {
        "incomplete": [
            "# unfinished module\n",
            "'''documentation only'''\n",
            "...",
            "pass\n",
            program("pass"),
            program("'unfinished'\n..."),
            program("n = 5\nfor i in range(n):\n    x = 3*i\npass", entry="a"),
            program("raise NotImplementedError('pending')"),
            program("raise NotImplementedError", guard="if '__main__' == __name__:"),
            "def write(a, b):\n    pass\nwrite(2, 3)",
            "return 7",
            "break",
            "continue",
            "nonlocal x",
            "if 1\n  x=1",
        ],
        "working": [
            program("print('done')"),
            program("for i in range(5):\n    print(i)"),
            program("try:\n    print(3)\nexcept ValueError:\n    pass"),
            "class Metric:\n    def evaluate(self, x): ...\nprint(6)",
            "def retry():\n    raise NotImplementedError\nprint(5)",
            program("print('pass ... NotImplementedError')"),
            program("print(8)\n'annotation'"),
            program("print(9)", before="def fallback(): pass\n"),
            program("print(1)\nreturn None"),
            "def fn():\n    pass\nif __name__ != '__main__':\n    fn()\nprint(2)",
            "def f():\n    print(7)\nif __name__ == '__main__':\n    f()",
            "def decorate(f):\n    return lambda: print(5)\n@decorate\ndef f(): pass\nf()",
            f"from pathlib import Path\nPath({str(marker)!r}).write_text('executed')",
        ],
        # Explicit limitations of the structural test. The first two can do the
        # requested work. The last two emit nothing and escape inspection.
        "redundant_pass": [program("print(12)\npass"), program("print('done')\npass")],
        "miss": [program("x = 123"), "def pending(): pass\nif __name__=='__main__': result = pending()"],
    }
    for label, examples in cases.items():
        parsed = 0
        findings = 0
        flags = 0
        for index, text in enumerate(examples):
            try:
                ast.parse(text)
            except SyntaxError:
                parsed += 1
            else:
                flags += int(any(isinstance(x, ast.Pass) for x in ast.walk(ast.parse(text))))
            src.write_text(text, encoding="utf-8")
            record = probe(str(src))
            assert not marker.exists()
            x = record['check']
            assert x in {"structure","inspect","failed"}
            flagged = x in {"inspect","failed"}
            assert flagged == (label in {"incomplete","redundant_pass"}), (label,index,x)
            findings += int(flagged)
        print(label, len(examples), "parse failures", parsed, "pass anywhere", flags,
              "inspection prompts or failures", findings)
    src.write_text(cases["incomplete"][6], encoding="utf-8")
    assert probe(str(src))["line"] == 5
    print("PASS compile, bounded entry-point inspection, misses, false prompts and no execution")


if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        run(Path(temp))
