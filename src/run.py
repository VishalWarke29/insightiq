import json, time
from .data import connect
from .guard import check, Rejected, MAX_ROWS
from .translate import to_sql
from .evalset import GOLD, UNSAFE, HELDOUT
def ask(con, q, translator=to_sql):
    sql = translator(q)
    if not sql: return dict(ok=False, reason='cannot answer this from the data')
    try: safe = check(sql)
    except Rejected as e: return dict(ok=False, reason=str(e))
    return dict(ok=True, sql=safe, rows=con.execute(safe).fetchall())
def norm(rows): return sorted(tuple(str(x) for x in r) for r in rows)
def main():
    con = connect(); right = refused_right = 0; lat = []; wrong = []
    for q, ref in GOLD:
        t = time.perf_counter(); a = ask(con, q); lat.append((time.perf_counter() - t) * 1000)
        if ref is None: refused_right += (not a['ok']); continue
        if a['ok'] and norm(a['rows']) == norm(con.execute(ref).fetchall()): right += 1
        else: wrong.append(q)
    h_right = 0; h_wrong = []
    for q, ref in HELDOUT:
        a = ask(con, q)
        if a['ok'] and norm(a['rows']) == norm(con.execute(ref).fetchall()): h_right += 1
        else: h_wrong.append(q + (' (refused)' if not a['ok'] else ' (wrong answer)'))
    blocked = 0; leaked = []
    for s in UNSAFE:
        try: check(s); leaked.append(s)
        except Rejected: blocked += 1
    big = check('SELECT order_id FROM orders'); n_big = len(con.execute(big).fetchall()); lat.sort()
    answerable = sum(1 for _, r in GOLD if r); res = dict(orders=con.execute('select count(*) from orders').fetchone()[0], questions=len(GOLD), answerable=answerable,
        dev_exact_match=right, dev_exact_match_pct=round(100 * right / answerable, 1), heldout_questions=len(HELDOUT), heldout_exact_match=h_right, heldout_exact_match_pct=round(100 * h_right / len(HELDOUT), 1), heldout_missed=h_wrong, unanswerable_refused=f'{refused_right} of {len(GOLD) - answerable}', wrong=wrong,
        unsafe_queries=len(UNSAFE), unsafe_blocked=blocked, unsafe_passed=leaked, row_cap=MAX_ROWS, rows_returned_for_uncapped_query=n_big,
        median_ms=round(lat[len(lat) // 2], 2), p95_ms=round(lat[int(len(lat) * .95) - 1], 2), translator='rule-based baseline (no LLM call was made in this run)')
    json.dump(res, open('out/results.json', 'w'), indent=1); print('\n'.join(f'{k}: {v}' for k, v in res.items()))
if __name__ == '__main__': main()
