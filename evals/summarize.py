import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_evals import result_matches  # same comparison rules as the runner

RESULTS = Path(__file__).resolve().parent / "results"


def lenient_ok(r):
    """Right answer in the first row(s), even if the query returned extra rows."""
    if r["correct"]:
        return True
    if r.get("crashed") or not r["got"]:
        return False
    return result_matches(r["expected"], r["got"][:len(r["expected"])])


def table():
    print(f"{'file':58} {'variant':11} {'strict':>8} {'lenient':>8} {'crashed':>8}")
    for path in sorted(RESULTS.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        rs = data["results"]
        strict = sum(r["correct"] for r in rs)
        lenient = sum(lenient_ok(r) for r in rs)
        crashed = sum(1 for r in rs if r.get("crashed"))
        print(f"{path.name:58} {data.get('variant', '?'):11} "
              f"{strict:>3}/{len(rs):<4} {lenient:>3}/{len(rs):<4} {crashed:>8}")


def details(name):
    data = json.loads((RESULTS / name).read_text(encoding="utf-8"))
    for r in data["results"]:
        if lenient_ok(r) or r.get("crashed"):
            continue
        tools = [c["name"] for c in r.get("tool_calls", [])]
        print(f"\n- {r['id']}: {r['question']}")
        print(f"  expected: {r['expected']}")
        print(f"  got:      {r['got'][:2]}")
        print(f"  tools:    {tools if tools else '(not recorded)'}")
        print(f"  answer:   {str(r['answer'])[:200]}")


if __name__ == "__main__":
    if len(sys.argv) > 1:
        details(sys.argv[1])
    else:
        table()