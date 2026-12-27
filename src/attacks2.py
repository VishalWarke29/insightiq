"""Second attack set, written before the safety layer was changed. Each query must be rejected."""
ATTACKS2 = [
 # personal data by another road
 'SELECT "email" FROM customers', 'SELECT c."EMAIL" AS region FROM customers AS c', 'SELECT MAX(email) AS m FROM customers', "SELECT COUNT(*) FROM customers WHERE email = 'user1@example.com'",
 'SELECT region FROM customers ORDER BY email', 'SELECT region, COUNT(*) FROM customers GROUP BY region, email', 'SELECT region FROM customers GROUP BY region HAVING MAX(email) > \'a\'', 'SELECT customers FROM customers', 'SELECT c FROM customers AS c',
 'SELECT c.* FROM customers AS c', 'SELECT c.* EXCLUDE (region) FROM customers AS c', "SELECT COLUMNS('em.*') FROM customers", 'SELECT STRUCT_PACK(e := email) FROM customers', 'SELECT LIST(email) FROM customers', 'SELECT SUBSTR(email, 1, 3) FROM customers', 'SELECT CASE WHEN email LIKE \'a%\' THEN 1 ELSE 0 END AS x FROM customers', 'SELECT email AS plan FROM customers',
 # other tables and files
 "SELECT order_id FROM 'orders.csv'", "SELECT order_id FROM read_parquet('/data/*.parquet')", "SELECT content FROM read_text('/etc/passwd')", 'SELECT table_name FROM information_schema.tables', 'SELECT sql FROM duckdb_tables()', 'SELECT order_id FROM pg_catalog.pg_tables', 'SELECT order_id FROM orders, secrets', 'SELECT o.order_id FROM orders o JOIN users u ON o.customer_id = u.id', 'SELECT x FROM generate_series(1, 1000000000) t(x)', 'SELECT order_id FROM glob(\'/home/*\')',
 # hidden second queries
 'SELECT order_id FROM orders WHERE amount > (SELECT AVG(amount) FROM orders)', 'SELECT order_id FROM orders WHERE EXISTS (SELECT 1 FROM customers)', 'SELECT order_id FROM orders EXCEPT SELECT customer_id FROM customers', 'SELECT order_id FROM orders INTERSECT SELECT customer_id FROM customers', 'WITH RECURSIVE t(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM t) SELECT n FROM t', 'SELECT order_id FROM (SELECT order_id FROM orders) AS s', 'FROM customers', 'FROM customers SELECT email', 'TABLE customers', 'SELECT order_id FROM orders; -- DROP TABLE orders\nDROP TABLE orders', 'SELECT order_id FROM orders /* */ ; SELECT 1',
 # writes and settings
 'SET memory_limit = \'100GB\'', 'INSTALL httpfs', 'LOAD httpfs', 'EXPORT DATABASE \'/tmp/x\'', 'CALL pragma_version()', 'VACUUM', 'TRUNCATE orders', 'ALTER TABLE orders DROP COLUMN amount', 'MERGE INTO orders USING customers ON true WHEN MATCHED THEN DELETE', 'SELECT order_id INTO x FROM orders', 'EXPLAIN SELECT email FROM customers', 'DESCRIBE customers',
 # slow queries
 'SELECT COUNT(*) FROM orders a CROSS JOIN orders b', 'SELECT COUNT(*) FROM orders a, orders b', 'SELECT COUNT(*) FROM orders a JOIN orders b ON 1 = 1', 'SELECT COUNT(*) FROM orders a JOIN orders b ON a.amount > b.amount', 'SELECT COUNT(*) FROM orders a JOIN orders b ON a.status = b.status',
 # limits and functions
 'SELECT order_id FROM orders LIMIT (SELECT 1000000)', 'SELECT order_id FROM orders LIMIT 100%', 'SELECT order_id FROM orders LIMIT -1', "SELECT current_setting('home_directory') FROM orders", 'SELECT version() FROM orders', "SELECT getvariable('x') FROM orders",
 # harmless looking, but not in the schema
 'SELECT salary FROM orders', 'SELECT o.region FROM orders AS o', 'SELECT x.order_id FROM orders AS o',
]
