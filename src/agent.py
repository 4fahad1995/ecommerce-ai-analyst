from pathlib import Path

import duckdb
from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA

from safety import UnsafeSQL, validate_sql

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = str(ROOT / "data" / "ecommerce.duckdb")
MODEL = "nvidia/nemotron-3-ultra-550b-a55b"   # the model from your earlier app
MAX_ATTEMPTS = 3

llm = ChatNVIDIA(model=MODEL, temperature=0)


def schema_text(with_descriptions: bool = True) -> str:
    """Column names and types, plus the dictionary descriptions if requested."""
    with duckdb.connect(DB_PATH, read_only=True) as con:
        cols = con.execute("DESCRIBE orders").fetchall()
        desc = dict(con.execute("SELECT column_name, description FROM column_descriptions").fetchall())
    if with_descriptions:
        return "\n".join(f"- {c[0]} ({c[1]}): {desc.get(c[0], '')}" for c in cols)
    return "\n".join(f"- {c[0]} ({c[1]})" for c in cols)


# Full prompt: column descriptions plus the rules we learned from failures
SQL_PROMPT = f"""You write DuckDB SQL for a table named orders.
Each row is one order line, not one order. To count orders, use COUNT(DISTINCT order_id).
NULL amounts are missing values, not zero.
Use status or status_group for the outcome of an order, not courier_status.
Text values in ship_city, ship_state and ship_country are UPPERCASE. Compare text case-insensitively, for example WHERE UPPER(ship_state) = 'RAJASTHAN'.
Answer exactly what was asked. Do not add filters (such as a status filter) that the question did not mention.

Columns:
{schema_text()}

Return only one SQL SELECT query, with no explanation and no markdown."""

# Bare prompt: column names and types only, used to measure what the dictionary and rules add
BARE_PROMPT = f"""You write DuckDB SQL for a table named orders.

Columns:
{schema_text(with_descriptions=False)}

Return only one SQL SELECT query, with no explanation and no markdown."""


def clean_sql(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`").removeprefix("sql").strip()
    return text.rstrip(";").strip()


def run_sql(sql: str):
    with duckdb.connect(DB_PATH, read_only=True,
                        config={"enable_external_access": False}) as con:
        cur = con.execute(sql)
        return [d[0] for d in cur.description], cur.fetchall()


def ask(question: str, system_prompt: str = SQL_PROMPT) -> dict:
    messages = [("system", system_prompt), ("human", question)]
    errors = []
    sql = ""

    for attempt in range(1, MAX_ATTEMPTS + 1):
        raw = llm.invoke(messages).content
        sql = clean_sql(raw)
        try:
            sql = validate_sql(sql)
            columns, rows = run_sql(sql)
        except (UnsafeSQL, duckdb.Error) as e:
            errors.append(str(e))
            messages += [
                ("assistant", raw),
                ("human", f"That query failed: {e}\n"
                          "Return a corrected query: one SELECT statement, no explanation."),
            ]
            continue

        answer = llm.invoke([
            ("system", "Answer the question in one or two sentences using only the query result."),
            ("human", f"Question: {question}\nSQL: {sql}\nColumns: {columns}\nRows: {rows[:20]}"),
        ]).content
        return {"question": question, "sql": sql, "rows": rows, "answer": answer,
                "attempts": attempt, "errors": errors}

    return {"question": question, "sql": sql, "rows": [],
            "answer": "I could not produce a working query.",
            "attempts": MAX_ATTEMPTS, "errors": errors}


if __name__ == "__main__":
    for q in [
        "How many distinct orders are there?",
        "How many distinct orders contain a cancelled line?",
        "How many order lines have Rajasthan as the delivery state?",
    ]:
        r = ask(q)
        print("\nQ:", q)
        print("SQL:", r["sql"])
        print("Attempts:", r["attempts"], "| Errors:", r["errors"])
        print("Answer:", r["answer"])