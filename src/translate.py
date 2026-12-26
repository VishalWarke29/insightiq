"""Question -> SQL. This rule-based translator is the baseline that runs with no API key.
An LLM translator can be plugged in with the same signature (question -> sql string); its output goes through guard.check too."""
import re
METRICS = [(r'average order|avg order|average amount', 'ROUND(AVG(o.amount), 2)', 'avg_order'), (r'how many orders|number of orders|order count|orders', 'COUNT(*)', 'orders'),
           (r'revenue|sales|total amount', 'ROUND(SUM(o.amount), 2)', 'revenue'), (r'how many customers|number of customers|customers', 'COUNT(DISTINCT o.customer_id)', 'customers')]
DIM_WORDS = [('region', 'c.region', 'region'), ('plan', 'c.plan', 'plan'), ('product', 'o.product', 'product'), ('month', "DATE_TRUNC('month', o.order_date)", 'month'), ('status', 'o.status', 'status')]
def find_dims(s):
    """A dimension counts when it follows by/per/each ("by region and plan"), is "monthly", or is the thing ranked ("top 3 regions")."""
    out = []; tail = ' '.join(re.findall(r'\b(?:by|per|each)\b([^?]*)', s))
    for word, e, a in DIM_WORDS:
        if re.search(rf'\b{word}s?\b', tail) or re.search(rf'top \d+ {word}s?\b', s) or (word == 'month' and 'monthly' in s): out.append((e, a))
    return out
OUT_OF_SCOPE = r'\bwhy\b|because|churn|poem|predict|forecast|joke|should'      # needs causes, opinions or data this schema does not have
FILTERS = [(r'\b(paid|refunded|failed)\b', "o.status = '{0}'"), (r'\b(north|south|east|west)\b', "c.region = '{0}'"), (r'\b(free|pro|team) (plan|customers|users)', "c.plan = '{0}'"),
           (r'\b(basic|plus|max|addon)\b', "o.product = '{0}'")]
MONTHS = dict(january=1, february=2, march=3, april=4, may=5, june=6, july=7, august=8, september=9, october=10, november=11)
def to_sql(q):
    s = q.lower()
    if re.search(OUT_OF_SCOPE, s): return None
    metric = next(((e, a) for p, e, a in METRICS if re.search(p, s)), None)
    if not metric: return None
    if re.search(r'average order|avg order', s): metric = (METRICS[0][1], METRICS[0][2])
    elif re.search(r'revenue|sales', s): metric = (METRICS[2][1], METRICS[2][2])
    dims = find_dims(s); where = []
    for p, tpl in FILTERS:
        m = re.search(p, s)
        if m and not (tpl.startswith('c.plan') and False): where.append(tpl.format(m.group(1)))
    for name, num in MONTHS.items():
        if re.search(rf'\bin {name}\b', s): where.append(f'MONTH(o.order_date) = {num}')
    top = re.search(r'top (\d+)', s)
    sel = ', '.join([f'{e} AS {a}' for e, a in dims] + [f'{metric[0]} AS {metric[1]}'])
    sql = f'SELECT {sel} FROM orders AS o JOIN customers AS c ON o.customer_id = c.customer_id'
    if where: sql += ' WHERE ' + ' AND '.join(where)
    if dims: sql += ' GROUP BY ' + ', '.join(a for _, a in dims) + (f' ORDER BY {metric[1]} DESC' if top or not any(a == 'month' for _, a in dims) else ' ORDER BY month')
    if top: sql += f' LIMIT {top.group(1)}'
    return sql
