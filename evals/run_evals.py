import json
import sys
import time
from collections import defaultdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

# Usage: python evals/run_evals.py [questions file] [full|bare]
QUESTIONS = ROOT / "evals" / (sys.argv[1] if len(sys.argv) > 1 else "questions.json")
VARIANT = sys.argv[2] if len(sys.argv) > 2 else "full"
RESULTS_DIR = ROOT / "evals" / "results"


def values_match(expected, got, tol=0.01):
    """Numbers match within a small tolerance, text matches ignoring case and spaces."""
    numeric = (int, float, Decimal)
    if isinstance(expected, numeric) and isinstance(got, numeric):
        return abs(float(expected) - float(got)) <= tol
    return str(expected).strip().upper() == str(got).strip().upper()


def result_matches(expected_rows, got_rows):
    """Same number of rows, and every expected value appears in the matching row.
    Column order and extra columns do not matter."""
    if len(got_rows) != len(expected_rows):
        return False
    for exp, got in zip(expected_rows, got_rows):
        remaining = list(got)
        for e in exp:
            idx = next((i for i, g in enumerate(remaining) if values_match(e, g)), None)
            if idx is None:
                return False
            remaining.pop(idx)
    return True

def ask_with_retry(question, prompt, ask, tries=6):
    """Call ask(), waiting longer each time the API rate limit (429) is hit."""
    for n in range(tries):
        try:
            return ask(question, prompt)
        except Exception as e:
            if any(code in repr(e) for code in ("429", "502", "503", "504")) and n < tries - 1:
                wait = 15 * (n + 1)
                print(f"   API error, waiting {wait}s")
                time.sleep(wait)
                continue
            raise

def main():
    from agent import BARE_PROMPT, MODEL, SQL_PROMPT, ask
    from agent_mcp import TOOLS_PROMPT, ask_tools, ask_tools_bare

    if VARIANT == "bare":
        prompt, agent_fn = BARE_PROMPT, ask
    elif VARIANT == "tools":
        prompt, agent_fn = TOOLS_PROMPT, ask_tools
    elif VARIANT == "tools_bare":
        prompt, agent_fn = TOOLS_PROMPT, ask_tools_bare
    else:
        prompt, agent_fn = SQL_PROMPT, ask

    print(f"questions: {QUESTIONS.name} | variant: {VARIANT} | prompt starts: "
          f"{prompt[:50]!r}")

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    only = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    if only:
        questions = [q for q in questions if q["id"] in only]
    results = []

    for i, q in enumerate(questions, 1):
        start = time.time()
        try:
            r = ask_with_retry(q["question"], prompt, agent_fn)
            got = [list(row) for row in r["rows"]]
            ok = result_matches(q["expected_result"], got)
            entry = {"sql": r["sql"], "got": got, "attempts": r["attempts"],
                     "errors": r["errors"], "answer": r["answer"], "crashed": None,
                     "tool_calls": r.get("tool_calls", [])}
        except Exception as e:  # API or other unexpected failure
            ok = False
            entry = {"sql": "", "got": [], "attempts": 0, "errors": [],
                     "answer": "", "crashed": repr(e)}
        entry.update(id=q["id"], difficulty=q["difficulty"], question=q["question"],
                     expected=q["expected_result"], correct=ok,
                     seconds=round(time.time() - start, 1))
        results.append(entry)
        print(f"[{i:2}/{len(questions)}] {'PASS' if ok else 'FAIL'}  {q['id']}")
        time.sleep(6)

    passed = sum(r["correct"] for r in results)
    print(f"\nAccuracy: {passed}/{len(results)} = {100 * passed / len(results):.1f}%")
    print(f"Crashed (API errors, not wrong answers): {sum(1 for r in results if r['crashed'])}")

    by_diff = defaultdict(lambda: [0, 0])
    for r in results:
        by_diff[r["difficulty"]][1] += 1
        by_diff[r["difficulty"]][0] += r["correct"]
    for d, (p, n) in by_diff.items():
        print(f"  {d:7} {p}/{n}")

    failures = [r for r in results if not r["correct"]]
    if failures:
        print("\nFAILURES")
        for r in failures:
            print(f"\n- {r['id']}: {r['question']}")
            print(f"  expected: {r['expected']}")
            print(f"  got:      {r['got'][:3]}")
            print(f"  sql:      {r['sql']}")
            if r["crashed"]:
                print(f"  crashed:  {r['crashed']}")

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RESULTS_DIR / f"{QUESTIONS.stem}_{VARIANT}_{stamp}.json"
    out.write_text(json.dumps({"model": MODEL, "variant": VARIANT,
                               "accuracy": passed / len(results),
                               "results": results}, indent=2, default=str), encoding="utf-8")
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()