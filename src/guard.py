"""The safety layer. Every query, whoever wrote it (rules or an LLM), must pass here before it touches the database.
It is an allow-list: a query passes only when every part of it is on the list. Version 1 listed the bad things, and
SELECT COLUMNS('em.*') went through and returned email addresses, because nobody had thought of it."""
import sqlglot
from sqlglot import exp
SCHEMA = {'orders': {'order_id', 'customer_id', 'product', 'amount', 'status', 'order_date'},
          'customers': {'customer_id', 'region', 'plan', 'signup_date', 'email'}}
BLOCKED_COLUMNS = {'email'}                      # personal data: never returned, filtered on or sorted by
JOIN_ON = 'customer_id'                          # the only allowed join, so no query can multiply the tables
MAX_ROWS = 1000
ALLOWED = {getattr(exp, n) for n in '''Select From Join Table TableAlias Column Identifier Alias Literal Boolean Null Star Paren Where Group Having Order Ordered Limit Distinct
 And Or Not EQ NEQ GT GTE LT LTE In Between Is Like Add Sub Mul Div Neg Case If Cast DataType DataTypeParam
 Count Sum Avg Min Max Median Round Abs Coalesce Nullif TimestampTrunc DateTrunc Year Month Quarter Day Dayname DayOfWeek Date TsOrDsToDate TsOrDsToTimestamp Var'''.split() if hasattr(exp, n)}
class Rejected(Exception): pass
def check(sql):
    """Return a safe version of the query, or raise Rejected with the reason."""
    try: trees = [t for t in sqlglot.parse(sql, read='duckdb', error_level=sqlglot.ErrorLevel.RAISE) if t is not None]
    except Exception as e: raise Rejected(f'cannot parse: {str(e)[:60]}')
    if len(trees) != 1: raise Rejected('exactly one statement is allowed')
    t = trees[0]
    if not isinstance(t, exp.Select): raise Rejected('only SELECT is allowed')
    nodes = list(t.walk())
    if sum(isinstance(n, exp.Select) for n in nodes) != 1: raise Rejected('a query inside a query is not allowed')
    for n in nodes:
        if type(n) not in ALLOWED: raise Rejected(f'{type(n).__name__} is not allowed')
    aliases = {}; used = []
    for tb in t.find_all(exp.Table):
        if not isinstance(tb.this, exp.Identifier) or tb.name.lower() not in SCHEMA or tb.db or tb.catalog: raise Rejected(f'unknown table {tb.sql()}')
        aliases[(tb.alias or tb.name).lower()] = tb.name.lower(); used.append(tb.name.lower())
    if not used: raise Rejected('no table')
    if len(set(used)) != len(used): raise Rejected('a table may be used once')
    joins = t.args.get('joins') or []
    for j in joins:
        on = j.args.get('on')
        if not (isinstance(on, exp.EQ) and all(isinstance(x, exp.Column) and x.name.lower() == JOIN_ON for x in (on.left, on.right)) and on.left.table.lower() != on.right.table.lower()): raise Rejected(f'tables are joined on {JOIN_ON} only')
    if any(not isinstance(s.parent, exp.Count) for s in t.find_all(exp.Star)): raise Rejected('SELECT * is not allowed; name the columns')
    names = {e.alias.lower() for e in t.expressions if e.alias}
    for c in t.find_all(exp.Column):
        n = c.name.lower()
        if n in BLOCKED_COLUMNS: raise Rejected(f'column {n} is personal data')
        if c.table and c.table.lower() not in aliases: raise Rejected(f'unknown table alias {c.table}')
        if not any(n in SCHEMA[x] for x in ([aliases[c.table.lower()]] if c.table else used)) and n not in names: raise Rejected(f'unknown column {n}')
    lim = t.args.get('limit'); k = MAX_ROWS
    if lim is not None:
        x = lim.expression
        if not isinstance(x, exp.Literal) or x.is_string or not x.name.isdigit() or any(v for a, v in lim.args.items() if a not in ('expression', 'this')): raise Rejected('LIMIT must be a plain number')
        k = min(MAX_ROWS, int(x.name))
    return t.limit(k).sql(dialect='duckdb')
