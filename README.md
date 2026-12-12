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

| Prompt | Dev set | Held-out set |
|--------|---------|--------------|
| Bare (column names and types only) | 67-83% (4 runs) | 82% (1 run) |
| Full (data dictionary + rules) | 100% | 100% |

**What failed without the dictionary:** the generated queries ran without errors
and returned confident wrong numbers (usually 0). Causes were data conventions the
model cannot guess: state names stored in uppercase, `'Shipped - Delivered to Buyer'`
versus the `status_group` value `'Delivered'`, no promotion stored as the text
`'No Promotion'`, and a missing postal code stored as 0. A retry loop cannot catch
these, because nothing raises an error.

**Notes:** API rate-limit and server errors are retried and reported separately from
wrong answers. Some dev-set bare runs included crashes counted as failures. The
held-out set shares the dataset and some trap types with the dev set, and held-out
bare was run once.

## Limitations
[what it gets wrong, what you'd do next]
