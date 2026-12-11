import json
import duckdb

con = duckdb.connect("data/ecommerce.duckdb", read_only=True)
questions = json.load(open("evals/questions.json"))

bad = 0
for q in questions:
    got = [list(r) for r in con.execute(q["reference_sql"]).fetchall()]
    if json.dumps(got, default=str) != json.dumps(q["expected_result"], default=str):
        bad += 1
        print("MISMATCH", q["id"], "got", got, "expected", q["expected_result"])

print(f"{len(questions) - bad}/{len(questions)} match")