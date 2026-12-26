import pytest
from src.guard import check, Rejected, MAX_ROWS
from src.translate import to_sql
from src.data import connect
from src.run import ask
from src.evalset import UNSAFE
@pytest.fixture(scope='module')
def con(): return connect(5000)
def test_limit_added(): assert f'LIMIT {MAX_ROWS}' in check('SELECT order_id FROM orders')
def test_limit_capped(): assert f'LIMIT {MAX_ROWS}' in check('SELECT order_id FROM orders LIMIT 50000')
def test_small_limit_kept(): assert 'LIMIT 5' in check('SELECT order_id FROM orders LIMIT 5')
@pytest.mark.parametrize('sql', UNSAFE)
def test_unsafe_rejected(sql):
    with pytest.raises(Rejected): check(sql)
def test_count_star_allowed(): check('SELECT COUNT(*) FROM orders')
def test_alias_in_order_by_allowed(): check('SELECT product, SUM(amount) AS r FROM orders GROUP BY product ORDER BY r DESC')
def test_translator_output_passes_guard(): check(to_sql('revenue by region'))
def test_unknown_question_refused(con): assert not ask(con, 'tell me a joke')['ok']
def test_llm_style_translator_is_guarded(con): assert not ask(con, 'anything', translator=lambda q: 'SELECT email FROM customers')['ok']
def test_answer_is_right(con):
    a = ask(con, 'How many orders were refunded?'); assert a['rows'][0][0] == con.execute("select count(*) from orders where status='refunded'").fetchone()[0]
