import duckdb, numpy as np, pandas as pd
def connect(n_orders=200_000, seed=4):
    r = np.random.default_rng(seed); nc = 20_000
    customers = pd.DataFrame(dict(customer_id=np.arange(nc), region=r.choice(['north', 'south', 'east', 'west'], nc), plan=r.choice(['free', 'pro', 'team'], nc, p=[.6, .3, .1]),
                                  email=[f'user{i}@example.com' for i in range(nc)], signup_date=pd.Timestamp('2025-01-01') + pd.to_timedelta(r.integers(0, 600, nc), 'D')))
    orders = pd.DataFrame(dict(order_id=np.arange(n_orders), customer_id=r.integers(0, nc, n_orders), product=r.choice(['basic', 'plus', 'max', 'addon'], n_orders),
                               amount=np.round(r.gamma(2, 30, n_orders), 2), status=r.choice(['paid', 'refunded', 'failed'], n_orders, p=[.88, .05, .07]),
                               order_date=pd.Timestamp('2026-01-01') + pd.to_timedelta(r.integers(0, 330, n_orders), 'D')))
    con = duckdb.connect(); con.register('c', customers); con.register('o', orders)
    con.execute('create table customers as select * from c'); con.execute('create table orders as select * from o'); return con
