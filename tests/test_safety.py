import pytest
from safety import UnsafeSQL, validate_sql


@pytest.mark.parametrize("sql", [
    "SELECT COUNT(*) FROM orders",
    "SELECT COUNT(*) FROM orders;",
    "WITH a AS (SELECT 1 AS x) SELECT * FROM a",
])
def test_allows_select(sql):
    assert validate_sql(sql)


@pytest.mark.parametrize("sql", [
    "DROP TABLE orders",
    "DELETE FROM orders",
    "UPDATE orders SET qty = 0",
    "INSERT INTO orders SELECT * FROM orders",
    "SELECT 1; DROP TABLE orders",
    "COPY orders TO 'out.csv'",
    "ATTACH 'other.db'",
    "PRAGMA database_list",
    "",
    "hello world",
])
def test_blocks_everything_else(sql):
    with pytest.raises(UnsafeSQL):
        validate_sql(sql)