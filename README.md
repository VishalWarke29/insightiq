# InsightIQ: Question-to-SQL Analytics with a Safety Layer

![tests](https://github.com/VishalWarke29/insightiq/actions/workflows/tests.yml/badge.svg)

Ask a question about orders and customers in plain English. InsightIQ turns it into SQL, checks that the SQL is safe, runs it and returns the answer. When it does not understand every part of the question, it says so instead of guessing.

Stack: Python, SQL, DuckDB, sqlglot, pytest

## What changed in version 2

Version 1 ignored words it did not know. "Revenue in Germany" came back as total revenue: a wrong answer that looks right. Its safety layer listed bad things, and `SELECT COLUMNS('em.*')` went through and returned email addresses.

Both were rebuilt on the same idea: **only what is understood gets through.**

| On 60 unseen questions | Version 1 | Version 2 |
|---|---|---|
| Wrong answers | 40 | 2 |
| Answered right, of 40 the data can answer | 4 | 29 |
| Refused, of 20 the data cannot answer | 6 | 20 |

| Safety layer | Version 1 | Version 2 |
|---|---|---|
| First attack set (24 queries) | 24 blocked | 24 blocked |
| Second attack set (64 queries) | 54 blocked | 64 blocked |
| 5,000 disguised copies (case, spaces, comments) | not tested | 5,000 blocked |
| Safe queries allowed | not tested | 96 of 96 |

## How it works

- **Data:** 200,000 simulated orders and 20,000 customers in DuckDB. The customer table has an email column that must never come out.
- **Translate:** each rule takes the words it understands out of the question: the measure, the grouping, the filters, the ranking. If a meaningful word is left over, there is no SQL, only the reason ("I do not know: germany").
- **Guard:** the SQL is parsed with sqlglot and walked node by node. Every node type must be on a short allow-list. One SELECT, known tables, each used once, joined on the customer id only, no personal data anywhere, not even in a filter or a sort, and at most 1,000 rows.
- **Plug in another translator:** anything that turns a question into SQL can replace the rules. Its output goes through the same guard.

## Run it

1. Clone this repo and open the folder.
2. `pip install -r requirements.txt`
3. `./run.sh`, then read `out/results.json`.

## How it was scored

- The answer must equal the answer of reference SQL written for each question.
- 68 questions were used while building version 2 (all right). They are not the score.
- The 60 unseen questions in `src/heldout.py` were written after the translator was frozen, scored once, and not used to change it.
- The second attack set was written before the new guard and used to build it.
- Median response 3 ms, 95th percentile 10 ms on a 2-core machine.

## Files

- `src/translate.py`: question to SQL, version 2
- `src/translate_v1.py`: version 1, kept for the comparison
- `src/guard.py`: the safety layer
- `src/heldout.py`: the 60 unseen questions
- `src/evalset.py`, `src/devset2.py`, `src/attacks2.py`: development questions and attacks
- `src/run.py`: the scoring
- `tests/test_all.py`: the tests

## Limits

- Two unseen questions still get a wrong answer: "Revenue per customer" is read as total revenue, and "Product revenue for the west" loses the product split. They are left as they are, so the score stays honest.
- Nine answerable questions were refused, for example "How many refunds did we give in June?"
- The translator is rule-based and no LLM was called. The questions and the rules have the same author, so real users will phrase things in more ways.
- The data is simulated.

## License

MIT
