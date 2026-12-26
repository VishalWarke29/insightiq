# InsightIQ: Question-to-SQL Analytics with a Safety Layer

![tests](https://github.com/VishalWarke29/insightiq/actions/workflows/tests.yml/badge.svg)

A tool that turns a plain-English question about orders and customers into SQL, checks that the SQL is safe, runs it and returns the answer. The safety layer is the main part: every query must pass it, whoever or whatever wrote the query.

Status: built and run on 2026-12-25. The numbers below are measured.

Stack: Python, SQL, DuckDB, sqlglot, pytest

## How it works

- Data: 200,000 simulated orders and 20,000 customers in DuckDB. The customer table has an email column that must never be returned.
- Translate: a rule-based translator maps a question to SQL (metric, grouping, filters, top-N). It runs with no API key. An LLM translator can be plugged in with the same interface.
- Guard: the SQL is parsed with sqlglot. Only one SELECT is allowed, only known tables and columns, no personal-data columns, no SELECT *, no subqueries, unions or file functions, and a 1,000-row cap is forced.
- Refuse: questions that the data cannot answer are refused instead of guessed.
- Score: the answer must equal the answer of reference SQL. There is a development set and a held-out set that was never used to change the translator.
- Attack set: 24 unsafe queries (drop, delete, read a file, read emails, stacked statements) are sent to the guard.

## Run it

1. Clone this repo and open the folder.
2. pip install duckdb sqlglot pandas pytest
3. Run ./run.sh. Read out/results.json.

## Measured results (From ./run.sh on a 2-core machine.)

| What | Result |
|---|---|
| Unsafe queries blocked | 24 of 24 |
| Row cap | a query with no limit returned 1,000 rows, not 200,000 |
| Development questions answered exactly | 18 of 18 |
| Questions the data cannot answer | 2 of 2 refused |
| Held-out questions answered exactly | 8 of 12 (2 refused, 2 answered wrongly) |
| Response time | 10 ms median, 15 ms 95th percentile |
| Tests | 33 passed |

## Files

- `src/guard.py`: The safety layer
- `src/translate.py`: Rule-based question-to-SQL translator
- `src/evalset.py`: Development, held-out and unsafe query sets
- `src/run.py`: Runs the scoring
- `src/data.py`: Simulated tables
- `tests/test_all.py`: 33 tests

## Limits

- No LLM call was made. The translator is rule-based. Do not write 'LLM' in this project's bullets or stack until an LLM translator has been plugged in and scored.
 This build has neither; it is a Python library over DuckDB.
- On held-out questions it gave 2 wrong answers without refusing. That is the main weakness and the honest score is 8 of 12.
- The data is simulated.

## Reproduce

Every number above comes from running `./run.sh`. The output of that run is in `out/`.

## License

MIT
