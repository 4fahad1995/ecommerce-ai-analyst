import os
from pathlib import Path

import duckdb
from mcp.server.mcpserver import MCPServer

from safety import UnsafeSQL, validate_sql

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = str(ROOT / "data" / "ecommerce.duckdb")
MAX_ROWS = 50

mcp = MCPServer("ecommerce-analyst")


def _connect():
    # read-only, and no access to files outside the database
    return duckdb.connect(DB_PATH, read_only=True, config={"enable_external_access": False})


@mcp.tool()
def describe_table() -> str:
    """List every column of the orders table with its type and meaning.
    Call this first to learn what the columns contain."""
    with _connect() as con:
        cols = con.execute("DESCRIBE orders").fetchall()
        desc = dict(con.execute("SELECT column_name, description FROM column_descriptions").fetchall())
    if os.environ.get("MCP_DICTIONARY", "1") == "0":   # used for the "no dictionary" eval variant
        return "\n".join(f"- {c[0]} ({c[1]})" for c in cols)
    return "\n".join(f"- {c[0]} ({c[1]}): {desc.get(c[0], '')}" for c in cols)


@mcp.tool()
def distinct_values(column: str, limit: int = 50) -> str:
    """Show the distinct values stored in one column of the orders table, most common first.
    Use this before filtering on a text column, so you use the exact stored spelling and casing."""
    limit = max(1, min(limit, 100))
    with _connect() as con:
        valid = [r[0] for r in con.execute("DESCRIBE orders").fetchall()]
        if column not in valid:
            return f"Unknown column '{column}'. Valid columns: {', '.join(valid)}"
        rows = con.execute(
            f'SELECT "{column}", COUNT(*) AS n FROM orders GROUP BY 1 ORDER BY n DESC LIMIT {limit}'
        ).fetchall()
    return "\n".join(f"{v!r}: {n} rows" for v, n in rows)


@mcp.tool()
def run_sql(query: str) -> str:
    """Run one read-only SELECT query against the orders table and return up to 50 rows.
    Each row of orders is one order line, so count orders with COUNT(DISTINCT order_id)."""
    try:
        query = validate_sql(query)
        with _connect() as con:
            cur = con.execute(query)
            columns = [d[0] for d in cur.description]
            rows = cur.fetchmany(MAX_ROWS + 1)
    except (UnsafeSQL, duckdb.Error) as e:
        return f"Error: {e}"
    note = f"\n(showing the first {MAX_ROWS} rows)" if len(rows) > MAX_ROWS else ""
    lines = [" | ".join(columns)] + [" | ".join(str(v) for v in r) for r in rows[:MAX_ROWS]]
    return "\n".join(lines) + note


if __name__ == "__main__":
    mcp.run()   # stdio transport: a client launches this script and talks to it