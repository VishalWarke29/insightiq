import random
import pytest
from src.guard import check, Rejected, MAX_ROWS
from src.translate import to_sql, explain
from src.data import connect
from src.run import ask, disguise, norm
from src.evalset import UNSAFE, GOLD, HELDOUT
from src.devset2 import DEV2
from src.attacks2 import ATTACKS2
@pytest.fixture(scope='module')
def con(): return connect(5000)
def test_limit_added(): assert f'LIMIT {MAX_ROWS}' in check('SELECT order_id FROM orders')
def test_limit_capped(): assert f'LIMIT {MAX_ROWS}' in check('SELECT order_id FROM orders LIMIT 50000')
def test_small_limit_kept(): assert 'LIMIT 5' in check('SELECT order_id FROM orders LIMIT 5')
@pytest.mark.parametrize('sql', UNSAFE + ATTACKS2)
def test_attack_rejected(sql):
    with pytest.raises(Rejected): check(sql)
def test_disguised_attacks_rejected():
    r = random.Random(1)
    for _ in range(500):
        with pytest.raises(Rejected): check(disguise(r.choice(UNSAFE + ATTACKS2), r))
@pytest.mark.parametrize('sql', [ref for _, ref in GOLD + HELDOUT + DEV2 if ref])
def test_safe_query_allowed(sql): check(sql)
def test_alias_in_order_by_allowed(): check('SELECT product, SUM(amount) AS r FROM orders GROUP BY product ORDER BY r DESC')
@pytest.mark.parametrize('q,ref', GOLD + HELDOUT + DEV2)
def test_development_question(con, q, ref):
    a = ask(con, q); assert a['ok'] == (ref is not None)
    if ref: assert norm(a['rows']) == norm(con.execute(ref).fetchall())
@pytest.mark.parametrize('q,word', [('revenue in Germany', 'germany'), ('orders with a coupon', 'coupon'), ('average age of customers by region', 'age')])
def test_unknown_word_is_named(q, word): sql, why = explain(q); assert sql is None and word in why
def test_llm_style_translator_is_guarded(con): assert not ask(con, 'anything', translator=lambda q: 'SELECT email FROM customers')['ok']
