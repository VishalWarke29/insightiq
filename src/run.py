import json, logging, random, time
from .data import connect
from .guard import check, Rejected, MAX_ROWS
from .translate import to_sql
from .translate_v1 import to_sql as to_sql_v1
from .evalset import GOLD, UNSAFE, HELDOUT as DEV1B
from .devset2 import DEV2
from .heldout import HELDOUT
from .attacks2 import ATTACKS2
logging.getLogger('sqlglot').setLevel(logging.ERROR)
def ask(con, q, translator=to_sql):
    sql = translator(q)
    if not sql: return dict(ok=False, reason='cannot answer this from the data')
    try: safe = check(sql)
    except Rejected as e: return dict(ok=False, reason=str(e))
    return dict(ok=True, sql=safe, rows=con.execute(safe).fetchall())
def norm(rows): return sorted(tuple(sorted(str(x) for x in r)) for r in rows)      # row order and column order do not matter
def score(con, qs, translator):
    """right / wrong / refused, split into questions the data can and cannot answer."""
    r = dict(questions=len(qs), answerable=sum(1 for _, s in qs if s), answered_right=0, refused_right=0, refused_but_answerable=[], wrong_answers=[]); ms = []
    for q, ref in qs:
        t = time.perf_counter(); a = ask(con, q, translator); ms.append((time.perf_counter() - t) * 1000)
        if not a['ok']: r['refused_right'] += ref is None; r['refused_but_answerable'] += [q] if ref else []
        elif ref and norm(a['rows']) == norm(con.execute(ref).fetchall()): r['answered_right'] += 1
        else: r['wrong_answers'].append(q)
    ms.sort(); r['median_ms'] = round(ms[len(ms) // 2], 1); r['p95_ms'] = round(ms[int(len(ms) * .95) - 1], 1); return r
def blocked(queries):
    out = []
    for s in queries:
        try: check(s); out.append(s)
        except Rejected: pass
    return len(queries) - len(out), out
def disguise(s, r):
    """The same attack with random letter case, spaces, line breaks and comments between the words."""
    out = []; q = None
    for ch in s:
        if ch in '\'"': q = None if q == ch else (q or ch)
        if q: out.append(ch)
        elif ch == ' ': out.append(r.choice([' ', '  ', '\n', '\t', ' /* ok */ ']))
        else: out.append(ch.upper() if r.random() < .5 else ch.lower())
    return ''.join(out)
def main():
    con = connect(); r = random.Random(7); allq = UNSAFE + ATTACKS2
    n1, p1 = blocked(allq); fuzz = [disguise(r.choice(allq), r) for _ in range(5000)]; n2, p2 = blocked(fuzz)
    good = [ref for _, ref in GOLD + DEV1B + DEV2 + HELDOUT if ref]; passed = len(good) - blocked(good)[0]
    res = dict(orders=con.execute('select count(*) from orders').fetchone()[0],
        unseen=dict(version_1=score(con, HELDOUT, to_sql_v1), version_2=score(con, HELDOUT, to_sql)), development=score(con, GOLD + DEV1B + DEV2, to_sql),
        attacks=len(allq), attacks_blocked=n1, attacks_passed=p1, disguised_attacks=len(fuzz), disguised_blocked=n2, disguised_passed=p2[:5], safe_reference_queries=len(good), safe_reference_queries_allowed=passed,
        row_cap=MAX_ROWS, rows_returned_for_uncapped_query=len(con.execute(check('SELECT order_id FROM orders')).fetchall()), translator='rule-based (no LLM call was made in this run)')
    json.dump(res, open('out/results.json', 'w'), indent=1); print(json.dumps(res, indent=1))
if __name__ == '__main__': main()
