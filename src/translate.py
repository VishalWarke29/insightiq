"""Question -> SQL, version 2. Every meaningful word must be understood, or the question is refused.
Version 1 (translate_v1.py) ignored words it did not know, so "revenue in Germany" came back as total revenue: a wrong answer that looks right.
Here each rule takes the words it understands out of the question. If a word is left over that is not plain filler, there is no SQL, only a reason.
An LLM translator can be plugged in with the same signature (question -> sql string); its output goes through guard.check too."""
import re
MONTHS = {m: i + 1 for i, m in enumerate('january february march april may june july august september october november december'.split())}
MONTHS |= {m[:3]: n for m, n in list(MONTHS.items()) if m != 'may'}
MRE = '(' + '|'.join(sorted(MONTHS, key=len, reverse=True)) + ')'
DIMS = {'region': 'c.region', 'plan': 'c.plan', 'product': 'o.product', 'status': 'o.status', 'month': "DATE_TRUNC('month', o.order_date)", 'quarter': 'QUARTER(o.order_date)', 'weekday': 'DAYNAME(o.order_date)'}
DRE = r'(region|plan|product|status|month|quarter|weekday|day of the week)(?:e?s)?'
VALUES = {'o.status': 'paid refunded failed'.split(), 'c.region': 'north south east west'.split(), 'c.plan': 'free pro team'.split(), 'o.product': 'basic plus max addon'.split()}
WORD = {v: col for col, vs in VALUES.items() for v in vs}
VRE = '(?:' + '|'.join(WORD) + ')'
MOST, LEAST = r'(?:most|highest|largest|biggest|greatest)', r'(?:fewest|lowest|smallest|least)'
FILLER = set('''a an the of for from in on at to by and or is are was were be did do does has have had with that who which what how much many total number count show me give tell list please
 all each per our we us i there their its it this these those order orders ordered ordering customer customers user users account accounts people plan plans product products region regions place placed make made
 buy bought buying spend spent spending bring brings brought in get gets got generate generates generated come comes came amount amounts value values size dollar dollars usd worth split broken down breakdown across
 between during then status statuses only just overall altogether item items purchase purchased purchases one ones as so far have'''.split())
class Unknown(Exception): pass
class Q:
    def __init__(s, q): s.t = ' ' + re.sub(r'[^a-z0-9$.% -]', ' ', q.lower().replace("'s", ' ').replace('add-on', 'addon').replace('$', ' ')).replace(' . ', ' ').strip(' .') + ' '
    def take(s, pat):
        """Find a pattern, take its words out of the question, return the match."""
        m = re.search(r'(?<![\w-])(?:' + pat + r')(?![\w-])', s.t)
        if m: s.t = s.t[:m.start()] + ' | ' + s.t[m.end():]
        return m
def metric(q):
    """Return (sql, alias, extra status) for the thing that is measured."""
    if q.take(r'(?:average|mean) number of orders per customer|orders per customer(?: on average)?'): return 'ROUND(COUNT(*) * 1.0 / COUNT(DISTINCT o.customer_id), 2)', 'orders_per_customer'
    m = q.take(r'(?:what )?(?:share|percentage|percent|proportion|fraction|%) of (?:all |the )?orders (?:that |which )?(?:were |was |are |is |got |have |had |being )?(paid|refunded|failed)') or q.take(r'(refund|failure|fail|payment)(?:ed)? rate')
    if m:
        st = {'refund': 'refunded', 'failure': 'failed', 'fail': 'failed', 'payment': 'paid'}.get(m.group(1), m.group(1))
        return f"ROUND(100.0 * SUM(CASE WHEN o.status = '{st}' THEN 1 ELSE 0 END) / COUNT(*), 2)", 'rate_pct'
    amt = r'(?: paid| refunded| failed)?(?: customer)?(?: orders?| purchase| sale)(?: amounts?| values?| sizes?)?'
    for word, fn, al in ((r'(?:average|avg|mean|typical)', 'AVG', 'avg_order'), (r'median', 'MEDIAN', 'median_order'), (r'(?:largest|biggest|highest|maximum)(?: single)?', 'MAX', 'largest_order'), (r'(?:smallest|lowest|minimum)(?: single)?', 'MIN', 'smallest_order')):
        m = re.search(rf'(?<![\w-]){word}({amt})(?![\w-])', q.t)
        if m:
            q.t = q.t[:m.start()] + ' ' + ' '.join(re.findall(r'paid|refunded|failed', m.group(1))) + ' ' + q.t[m.end():]
            return f'ROUND({fn}(o.amount), 2)', al
    if q.take(r'revenue|sales|turnover|total amount|total order amount|spend|spent|income'): return 'ROUND(SUM(o.amount), 2)', 'revenue'
    m = re.search(r'(?:how many|number of|count of|count) .*?\b(orders?|customers?|users?|people|accounts?)\b', q.t) or re.search(r'\b(orders|customers|users)\b', q.t)
    if not m: raise Unknown('no measure I know in the question')
    return ('COUNT(*)', 'orders') if m.group(1).startswith('order') else ('COUNT(DISTINCT o.customer_id)', 'customers')
def filters(q):
    w = []
    # dates
    span = r'(?:between|from) ' + MRE + r' (?:and|to|until|through) ' + MRE
    if m := q.take(span): w.append(f'MONTH(o.order_date) BETWEEN {MONTHS[m.group(1)]} AND {MONTHS[m.group(2)]}')
    if m := q.take(r'(?:in |during )?(?:the )?(first|second|third|fourth|last) quarter(?: of the year)?') or q.take(r'(?:in |during )?q([1-4])'):
        n = {'first': 1, 'second': 2, 'third': 3, 'fourth': 4, 'last': 4}.get(m.group(1)) or int(m.group(1)); w.append(f'MONTH(o.order_date) BETWEEN {3 * n - 2} AND {3 * n}')
    if m := q.take(r'(?:in |during )?(?:the )?(first|second) half(?: of the year)?'): w.append('MONTH(o.order_date) ' + ('<= 6' if m.group(1) == 'first' else '>= 7'))
    if m := q.take(r'(before|after|since) ' + MRE): w.append(f"MONTH(o.order_date) {dict(before='<', after='>', since='>=')[m.group(1)]} {MONTHS[m.group(2)]}")
    if m := q.take(rf'(?:in|during|for) ({MRE}(?:(?: and| or|) {MRE})*)'):
        ns = sorted({MONTHS[x] for x in re.findall(MRE, m.group(1))}); w.append('MONTH(o.order_date) IN (' + ', '.join(map(str, ns)) + ')')
    if m := q.take(r'(?:who |that )?(?:signed up|joined|registered|signed on)(?: in| during) (20\d\d)'): w.append(f'YEAR(c.signup_date) = {m.group(1)}')
    if m := q.take(r'(?:who |that )?(?:signed up|joined|registered|signed on) (before|after|since) (20\d\d)'): w.append(f"YEAR(c.signup_date) {dict(before='<', after='>', since='>=')[m.group(1)]} {m.group(2)}")
    if m := q.take(r'(?:in|during) (20\d\d)'): w.append(f'YEAR(o.order_date) = {m.group(1)}')
    # amounts
    num = r'(\d+(?:\.\d+)?)(?: dollars| usd)?'
    if m := q.take(rf'(?:worth |of )?between {num} and {num}'): w.append(f'o.amount BETWEEN {m.group(1)} AND {m.group(2)}')
    if m := q.take(rf'(?:worth )?(over|above|more than|greater than|at least|under|below|less than|at most|up to) {num}'):
        w.append('o.amount ' + {'at least': '>=', 'at most': '<=', 'up to': '<='}.get(m.group(1), '>' if m.group(1) in ('over', 'above', 'more than', 'greater than') else '<') + ' ' + m.group(2))
    # named values: "excluding refunded", "north and south", "free plan"
    lst = rf'({VRE}(?:(?: ?,| and| or|) (?:the )?{VRE})*)'
    for pat, neg in ((rf'(?:excluding|except(?: for)?|without|other than|not|apart from|ignoring|minus|leaving out)(?: the| any| all)* {lst}', True), (rf'non-({VRE})', True), (lst, False)):
        while m := q.take(pat):
            got = {}
            for v in re.findall(VRE, m.group(1)): got.setdefault(WORD[v], []).append(v)
            for col, vs in got.items(): w.append(f"{col} {'NOT IN' if neg else 'IN'} (" + ', '.join(f"'{v}'" for v in vs) + ')')
    cols = [x.split(' ')[0] for x in w if ' IN (' in x and ' NOT ' not in x]
    if len(cols) != len(set(cols)): raise Unknown('the same field is filtered twice')
    return w
def groups(q):
    """Return (dimensions, sort direction, limit)."""
    way = lim = None; dims = []
    key = lambda d: 'weekday' if d.startswith('day') else d
    if m := q.take(rf'(top|bottom|best|worst) (\d+) {DRE}(?: by| in terms of| for)?'): way, lim, dims = ('DESC' if m.group(1) in ('top', 'best') else 'ASC'), int(m.group(2)), [key(m.group(3))]
    elif m := q.take(rf'(?:which|what) {DRE}'):
        dims = [key(m.group(1))]; lim = 1
        if q.take(MOST) : way = 'DESC'
        elif q.take(LEAST): way = 'ASC'
        else: raise Unknown('which one: by most or by least?')
    for m in iter(lambda: q.take(rf'(?:(?:split|broken down|grouped|breakdown) by|by|per|for each|for every|each|every|across)(?: the| all| order| customer)* {DRE}((?:(?: ?,| and| by| per|) {DRE})*)'), None):
        dims += [key(d) for d in re.findall(DRE, m.group(0))]
    if q.take('monthly'): dims.append('month')
    if q.take('quarterly'): dims.append('quarter')
    return list(dict.fromkeys(dims)), way, lim
def explain(question):
    """Return (sql, None), or (None, reason) when any part of the question is not understood."""
    q = Q(question)
    try:
        dims, way, lim = groups(q); expr, alias = metric(q); where = filters(q)
        left = [w for w in re.findall(r'[a-z0-9%-]+(?:\.\d+)?', q.t) if w not in FILLER]
        if left: raise Unknown('I do not know: ' + ', '.join(dict.fromkeys(left)))
    except Unknown as e: return None, str(e)
    sql = 'SELECT ' + ', '.join([f'{DIMS[d]} AS {d}' for d in dims] + [f'{expr} AS {alias}']) + ' FROM orders AS o JOIN customers AS c ON o.customer_id = c.customer_id'
    if where: sql += ' WHERE ' + ' AND '.join(where)
    if dims: sql += ' GROUP BY ' + ', '.join(DIMS[d] for d in dims) + f' ORDER BY {alias} {way or "DESC"}'
    if lim: sql += f' LIMIT {lim}'
    return sql, None
def to_sql(question): return explain(question)[0]
