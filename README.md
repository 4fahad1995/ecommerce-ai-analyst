# E-commerce AI Analyst

Ask questions about messy e-commerce data in plain English. An LLM
agent writes SQL, retries on errors, and returns the answer together
with the query it used.

## Status
Week 1: [dataset chosen, cleaning in progress]

## Why this project
[2-3 sentences: the problem, why messy data is hard for LLMs]

## How it works
[architecture diagram or a short numbered list:
question -> agent -> SQL tool -> DuckDB -> answer + query]

## Quick start
1. `pip install -r requirements.txt`
2. Download the dataset from [link] into `data/raw/`
3. `python build_db.py`
4. Copy `.env.example` to `.env` and add your API key
5. `streamlit run src/app.py`

## Data
Source: [link and license]. Problems found and fixes: see
`docs/cleaning_log.md`.

## Design decisions
- **DuckDB:** embedded, no server, anyone can run it with Python.
  Trade-off: single-writer, so not meant for concurrent production use.
- **Read-only SQL with validation:** [what you block and why]
- **Retry loop:** [how errors go back to the model]

## Evaluation

Scoring is by execution accuracy: the result of the agent's SQL must match the
verified reference result. Two question sets:

- **Dev set (24 questions):** used while tuning the prompt.
- **Held-out set (22 questions):** written afterwards, with different wording and columns.

| Setup | Dev set (24) | Held-out set (22) |
|-------|--------------|-------------------|
| Bare prompt (column names and types only) | 67-83% (4 runs) | 82% (1 run) |
| Bare prompt + MCP tools, no dictionary | 87.5% (1 run) | 86% (1 run) |
| Bare prompt + MCP tools + dictionary via tool | 87.5% (1 run) | 86% (1 run, 2 API crashes) |
| Full prompt (dictionary + rules) | 100% (3 runs) | 100% (2 runs) |

Scoring is strict execution accuracy: the agent's final SQL result must match the
verified reference. A lenient score (right answer in the first row, extra rows
ignored) is also tracked and adds 0-2 questions per run.

**Findings:**
- Without tools or a dictionary, failures were data conventions the model cannot
  guess (uppercase state names, 'No Promotion' stored as text, full status names).
  These returned confident wrong numbers (usually 0) and raised no errors, so the
  retry loop could not catch them.
- An MCP `distinct_values` tool let the agent look up stored values before
  filtering, recovering most of those failures without any hand-written rules.
- Conventions a lookup cannot reveal (a missing postal code stored as 0, returns
  recorded in `status_group`) still needed explicit rules, which is why the full
  prompt scored highest.

**Limits:** small question sets (a one-question difference is about 4%), mostly
single runs, and the held-out set shares a dataset with the dev set. API rate
limits and server errors are retried and reported separately from wrong answers.
