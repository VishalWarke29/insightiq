"""The safety layer. Every query, whoever wrote it (rules or an LLM), must pass here before it touches the database."""
import sqlglot
from sqlglot import exp
SCHEMA = {'orders': {'order_id', 'customer_id', 'product', 'amount', 'status', 'order_date'},
          'customers': {'customer_id', 'region', 'plan', 'signup_date', 'email'}}
BLOCKED_COLUMNS = {'email'}                      # personal data: never returned
MAX_ROWS = 1000
class Rejected(Exception): pass
def check(sql):
    """Return a safe version of the query, or raise Rejected with the reason."""
    try: trees = sqlglot.parse(sql, read='duckdb')
    except Exception as e: raise Rejected(f'cannot parse: {str(e)[:60]}')
    trees = [t for t in trees if t is not None]
    if len(trees) != 1: raise Rejected('exactly one statement is allowed')
    t = trees[0]
    if not isinstance(t, exp.Select): raise Rejected('only SELECT is allowed')
    for bad in (exp.Insert, exp.Update, exp.Delete, exp.Drop, exp.Create, exp.Alter, exp.Command, exp.Into, exp.Union, exp.Subquery, exp.With):
        if t.find(bad): raise Rejected(f'{bad.__name__} is not allowed')
    aliases = {}
    for tb in t.find_all(exp.Table):
        if tb.name.lower() not in SCHEMA or tb.db or tb.catalog: raise Rejected(f'unknown table {tb.sql()}')
        aliases[(tb.alias or tb.name).lower()] = tb.name.lower()
    if not aliases: raise Rejected('no table')
    if t.find(exp.Star) and not all(isinstance(s.parent, exp.Count) for s in t.find_all(exp.Star)): raise Rejected('SELECT * is not allowed; name the columns')
    out_names = {e.alias.lower() for e in t.expressions if e.alias}
    for c in t.find_all(exp.Column):
        n = c.name.lower()
        if n in BLOCKED_COLUMNS: raise Rejected(f'column {n} is personal data')
        tables = [aliases[c.table.lower()]] if c.table and c.table.lower() in aliases else list(aliases.values())
        if c.table and c.table.lower() not in aliases: raise Rejected(f'unknown table alias {c.table}')
        if not any(n in SCHEMA[x] for x in tables) and n not in out_names: raise Rejected(f'unknown column {n}')
    for f in t.find_all(exp.Anonymous): raise Rejected(f'function {f.name} is not allowed')
    lim = t.args.get('limit'); n = MAX_ROWS
    if lim is not None:
        try: n = min(MAX_ROWS, int(lim.expression.name))
        except Exception: raise Rejected('LIMIT must be a number')
    return t.limit(n).sql(dialect='duckdb')
