import asyncio
import sys
from pathlib import Path

from dotenv import load_dotenv
from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_nvidia_ai_endpoints import ChatNVIDIA
from mcp import Client, StdioServerParameters

from agent import MODEL, run_sql as execute_sql

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
MAX_STEPS = 8

llm = ChatNVIDIA(model=MODEL, temperature=0)

# Deliberately short: no data-specific rules. The tools are meant to supply that knowledge.
TOOLS_PROMPT = """You answer questions about an e-commerce orders table (DuckDB) using the tools provided.
Check the values stored in a column before you filter on it.
When you have the answer, state it in one or two sentences."""


def server_params(with_dictionary: bool) -> StdioServerParameters:
    return StdioServerParameters(command=sys.executable,
                                 args=[str(ROOT / "src" / "mcp_server.py")],
                                 env={"MCP_DICTIONARY": "1" if with_dictionary else "0"})


async def _ask_tools(question: str, system_prompt: str, with_dictionary: bool) -> dict:
    async with Client(server_params(with_dictionary)) as client:
        listed = await client.list_tools()
        schemas = [{"type": "function",
                    "function": {"name": t.name,
                                 "description": t.description or "",
                                 "parameters": getattr(t, "input_schema", None) or t.inputSchema}}
                   for t in listed.tools]
        model = llm.bind_tools(schemas)

        messages = [SystemMessage(content=system_prompt), HumanMessage(content=question)]
        tool_calls, last_sql, answer = [], "", ""

        for step in range(1, MAX_STEPS + 1):
            ai = model.invoke(messages)
            messages.append(ai)
            if not ai.tool_calls:
                answer = ai.content
                break
            for call in ai.tool_calls:
                result = await client.call_tool(call["name"], call["args"])
                text = result.content[0].text
                tool_calls.append({"name": call["name"], "args": call["args"],
                                   "failed": text.startswith("Error")})
                if call["name"] == "run_sql" and not text.startswith("Error"):
                    last_sql = call["args"].get("query", "")
                messages.append(ToolMessage(content=text, tool_call_id=call["id"]))
        else:
            answer = "I could not finish within the step limit."

    # Re-run the last successful query locally, so the eval can score its result
    rows = []
    if last_sql:
        try:
            _, rows = execute_sql(last_sql)
        except Exception:
            rows = []
    return {"question": question, "sql": last_sql, "rows": rows, "answer": answer,
            "attempts": len(tool_calls), "errors": [], "tool_calls": tool_calls}


def ask_tools(question: str, system_prompt: str = TOOLS_PROMPT) -> dict:
    """Tools available, and describe_table includes the dictionary descriptions."""
    return asyncio.run(_ask_tools(question, system_prompt, with_dictionary=True))


def ask_tools_bare(question: str, system_prompt: str = TOOLS_PROMPT) -> dict:
    """Tools available, but describe_table returns only column names and types."""
    return asyncio.run(_ask_tools(question, system_prompt, with_dictionary=False))


if __name__ == "__main__":
    r = ask_tools_bare("How many order lines have Rajasthan as the delivery state?")
    for c in r["tool_calls"]:
        print("tool:", c["name"], c["args"])
    print("SQL:", r["sql"])
    print("Answer:", r["answer"])