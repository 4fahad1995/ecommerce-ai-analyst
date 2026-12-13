import asyncio
import sys
from pathlib import Path

from mcp import Client, StdioServerParameters

ROOT = Path(__file__).resolve().parent.parent


async def main():
    server = StdioServerParameters(command=sys.executable,
                                   args=[str(ROOT / "src" / "mcp_server.py")])
    async with Client(server) as client:
        tools = await client.list_tools()
        print("Tools:", [t.name for t in tools.tools])

        for name, args in [
            ("distinct_values", {"column": "ship_state", "limit": 3}),
            ("run_sql", {"query": "SELECT COUNT(DISTINCT order_id) FROM orders"}),
            ("run_sql", {"query": "DROP TABLE orders"}),
        ]:
            result = await client.call_tool(name, args)
            print(f"\n{name} {args}\n{result.content[0].text}")


asyncio.run(main())