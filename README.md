# E-commerce AI Analyst

Ask questions about messy e-commerce order data in plain English. An LLM agent writes
SQL, checks it, runs it on a local DuckDB database and answers, showing the query it used.

The project is built around measurement: a verified question set, a held-out set, and an
ablation that shows what each part of the system (data dictionary, prompt rules, MCP tools)
actually contributes.

## Why this project

Asking an LLM questions about a database looks easy on tutorial data and goes wrong on real data. Real
tables have conventions nobody documented: state names in uppercase, "no promotion" stored as the text
`No Promotion`, a missing postal code stored as `0`. A model that guesses these conventions writes a
query that runs without any error and returns a confident, wrong number. A retry loop cannot catch
that, because nothing fails.

This project uses a real, messy dataset to study that problem. It builds a text-to-SQL agent, puts a
safety layer around it, and measures what actually reduces wrong answers: a data dictionary, explicit
prompt rules, or tools that let the agent look at the data before it filters. The aim is not a demo that
works on three hand-picked questions, but a system with measured accuracy, known failure modes and
honest limits.

## What it does

- Cleans a real, messy dataset (about 129,000 Amazon India order lines) with a reproducible script.
- Loads it into DuckDB with explicit column types and a data dictionary table.
- Answers questions with a text-to-SQL agent that retries when a query fails.
- Only runs a single read-only `SELECT`. Everything else is rejected before it reaches the database.
- Exposes the same database to any MCP client through an MCP server with three tools.
- Scores every version of the agent against 46 questions with verified answers.

## Quick start

Tested on Python 3.12.

1. Install the packages:
   ```
   pip install -r requirements.txt
   ```
2. Download the dataset from Kaggle (link under Data) and put `Amazon Sale Report.csv` in `data/raw/`.
3. Clean the data and build the database:
   ```
   python clean_data.py
   python build_db.py
   ```
4. Add your NVIDIA API key. Copy `.env.example` to `.env` (`copy .env.example .env` on Windows,
   `cp .env.example .env` on macOS and Linux) and set:
   ```
   NVIDIA_API_KEY=your-key-here
   ```
5. Ask something:
   ```
   python src/agent.py
   ```

Check the setup without an API key:
```
python check_reference.py   # runs the 24 reference queries against the database
pytest                      # tests for the SQL safety check
```

## How it works

```
question
   |
   v
LLM writes SQL  <---- error message (up to 3 attempts)
   |                         ^
   v                         |
safety check (one SELECT only) --> DuckDB (read-only) --+
   |
   v
answer + the SQL that produced it
```

There are two agents that share the same database:

- **`src/agent.py`:** the model gets the schema and the data dictionary in its prompt and writes one query per attempt.
- **`src/agent_mcp.py`:** the model gets three tools from the MCP server (`describe_table`, `distinct_values`, `run_sql`) and decides which to call, for up to 8 steps.

## Data

- **Source:** E-Commerce Sales Dataset on Kaggle, file `Amazon Sale Report.csv`:
  https://www.kaggle.com/datasets/thedevastator/unlock-profits-with-e-commerce-sales-data
- Check the license on that page before reusing the data. The raw and cleaned files are not stored in this repo.
- **Shape after cleaning:** 128,969 order lines in 23 columns, covering 120,378 distinct orders,
  from 2022-03-31 to 2022-06-29.
- **Every row is one order line, not one order.** Counting orders needs `COUNT(DISTINCT order_id)`.
- Every cleaning step, the row counts affected and the problems deliberately left unfixed are in
  [`docs/cleaning_log.md`](docs/cleaning_log.md).

## Design decisions

- **DuckDB, not PostgreSQL.** One embedded file and no server, so anyone with Python can rebuild and run
  the project. The trade-off is a single writer, which does not matter for a read-only analytics app.
- **Data dictionary stored in the database.** `build_db.py` writes a `column_descriptions` table and the agent
  reads it. The build fails if a column has no description.
- **Read-only, and checked twice.** The database connection is read-only with external file access
  disabled, and `src/safety.py` uses DuckDB's own parser to allow exactly one `SELECT` (including `WITH`
  queries). The validator has its own tests.
- **Retry loop.** Parse errors, rejected queries and database errors go back to the model with the error message.
- **MCP server.** The same read-only database is available to any MCP client. `distinct_values` checks the column
  name against the real column list before using it, and results are capped at 50 rows.
- **Scoring by execution result.** A question passes when the result of the agent's final SQL matches a verified
  reference result (numbers within 0.01, text ignoring case), not when the sentence sounds right.

## Evaluation

Two question sets, each with reference SQL and verified results (`evals/`):

- **Dev set (24 questions):** used while tuning the prompt.
- **Held-out set (22 questions):** written afterwards, with different wording and columns.

Several questions are deliberate traps: counting lines versus orders, NULL versus 0, and values stored
in a form the model would not guess.

| Setup | Dev set (24) | Held-out set (22) |
|-------|--------------|-------------------|
| Bare prompt (column names and types only) | 67-83% (4 runs) | 82% (1 run) |
| Bare prompt + MCP tools, no dictionary | 87.5% (1 run) | 86% (1 run) |
| Bare prompt + MCP tools + dictionary via tool | 87.5% (1 run) | 86% (1 run, 2 API crashes) |
| Full prompt (dictionary + rules) | 100% (3 runs) | 100% (2 runs) |

Scoring is strict by default. A lenient score (right answer in the first row, extra rows ignored) is also
reported by `evals/summarize.py` and adds 0 to 2 questions per run.

### Findings

- Without tools or a dictionary, failures were data conventions a model cannot guess: state names stored in
  uppercase, "no promotion" stored as the text `No Promotion`, and full status names such as
  `Shipped - Delivered to Buyer`. These queries ran without errors and returned confident wrong numbers
  (usually 0), so the retry loop could not catch them.
- An MCP `distinct_values` tool let the agent look up stored values before filtering, recovering most of those
  failures without any hand-written rules.
- Conventions a lookup cannot reveal (a missing postal code stored as 0, returns recorded in `status_group`)
  still needed explicit rules, which is why the full prompt scored highest.

### Reproduce

```
python evals/run_evals.py questions.json full             # or: bare, tools, tools_bare
python evals/run_evals.py questions_heldout.json bare
python evals/run_evals.py questions.json tools_bare b2b_lines,easyship_lines   # selected questions only
python evals/summarize.py                                  # table of every saved run
python evals/summarize.py <results file name>              # failures from one run
```
Results are saved in `evals/results/`, including the SQL and tool calls for each question. A full run can take
a long time because of API rate limits. Rate-limit and server errors are retried and reported separately from
wrong answers.

## Limitations

- The question sets are small: one question is about 4 percentage points. Most setups were run once.
- The held-out set uses the same dataset as the dev set and shares some trap types with it, so it shows that the
  rules generalise to new questions, not to a new dataset.
- The full prompt's rules were written after seeing failures on the dev set.
- Single table only. There are no joins, and no answers that need several tables or documents.
- The agent answers one question at a time and keeps no conversation history.
- There is no web interface yet.

## Project layout

```
README.md
requirements.txt
.env.example
clean_data.py          raw CSV -> cleaned CSV (with assertions)
build_db.py            cleaned CSV -> DuckDB database + data dictionary
check_reference.py     runs the reference queries against the database
src/
  agent.py             text-to-SQL agent (schema + dictionary prompt, retry loop)
  agent_mcp.py         agent that calls tools through an MCP client
  mcp_server.py        MCP server: describe_table, distinct_values, run_sql
  safety.py            single-SELECT validator
scripts/try_mcp.py     calls the MCP server directly
evals/
  questions.json       dev set (24)
  questions_heldout.json  held-out set (22)
  run_evals.py         runs a question set against one agent variant
  summarize.py         summary of saved runs
  results/             saved run results
tests/test_safety.py   tests for the SQL validator
docs/cleaning_log.md   every cleaning decision
```

## Next

- Hybrid retrieval (keyword and vector search) with reranking and cited answers over product text.
- An orchestrator that routes questions between the SQL agent and document search.
- Deployment with Docker and a small web interface.
