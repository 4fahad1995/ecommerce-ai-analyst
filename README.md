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
[N] test questions with known answers.
| Version | Accuracy |
|---------|----------|
| Baseline | [x]% |

## Limitations
[what it gets wrong, what you'd do next]