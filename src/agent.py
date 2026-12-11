from pathlib import Path

import duckdb
from dotenv import load_dotenv
from langchain_nvidia_ai_endpoints import ChatNVIDIA

from safety import validate_sql

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = str(ROOT / "data" / "ecommerce.duckdb")
MODEL = "nvidia/nemotron-3-ultra-550b-a55b"   # the model from your earlier app

llm = ChatNVIDIA(model=MODEL, temperature=0)


def schema_text() -> str:
    """Column names, types and descriptions, read from the database."""
    with duckdb.connect(DB_PATH, read_only=True) as con:
        cols = con.execute("DESCRIBE orders").fetchall()
        desc = dict(con.execute("SELECT column_name, description FROM column_descriptions").fetchall())
    return "\n".join(f"- {c[0]} ({c[1]}): {desc.get(c[0], '')}" for c in cols)


SQL_PROMPT = f"""You write DuckDB SQL for a table named orders.
Each row is one order line, not one order. To count orders, use COUNT(DISTINCT order_id).
NULL amounts are missing values, not zero.
Use status or status_group for the outcome of an order, not courier_status.

Columns:
{schema_text()}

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


def ask(question: str) -> dict:
    sql = clean_sql(llm.invoke([("system", SQL_PROMPT), ("human", question)]).content)
    sql = validate_sql(sql)
    columns, rows = run_sql(sql)
    shown = rows[:20]
    answer = llm.invoke([
        ("system", "Answer the question in one or two sentences using only the query result."),
        ("human", f"Question: {question}\nSQL: {sql}\nColumns: {columns}\nRows: {shown}"),
    ]).content
    return {"question": question, "sql": sql, "rows": rows, "answer": answer}


if __name__ == "__main__":
    result = ask("How many distinct orders are there?")
    print("SQL:", result["sql"])
    print("Rows:", result["rows"][:5])
    print("Answer:", result["answer"])