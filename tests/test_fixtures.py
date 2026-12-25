import psycopg
import pytest

from evaluation.practice import SIZES


@pytest.mark.postgres
@pytest.mark.practice
def test_live_pack_and_permissions(practice):
    db, cases = practice
    assert len({case["session_id"] for case in cases}) == 26
    assert sum(case["handoff"] for case in cases) == 5
    assert sum(SIZES.values()) == 7626
    with psycopg.connect(db.url, autocommit=True) as conn:
        assert conn.execute("SHOW transaction_read_only").fetchone() == ("on",)
        assert conn.execute("""
          SELECT count(*) FROM information_schema.table_constraints
          WHERE table_schema='public' AND constraint_type='FOREIGN KEY'
        """).fetchone() == (0,)
        assert conn.execute("""
          SELECT count(*) FROM pg_catalog.pg_constraint
          WHERE connamespace='public'::regnamespace AND contype='f'
        """).fetchone() == (7,)
        assert conn.execute("SELECT sum(qty_available) FROM stock").fetchone() == (6482,)
        assert conn.execute("SELECT count(*) FROM orders WHERE delivered_on IS NULL").fetchone() == (
            435,
        )
        assert conn.execute("SELECT count(*) FROM stores WHERE weekly_off='None'").fetchone() == (2,)
        assert conn.execute("SELECT count(*) FROM customers WHERE mobile IS NOT NULL").fetchone() == (
            700,
        )
        assert conn.execute(
            "SELECT sum(order_total) FROM orders JOIN order_items USING(order_id)"
        ).fetchone() == (388019323,)
        conn.execute("SET default_transaction_read_only=off")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            conn.execute("UPDATE stock SET qty_available=0 WHERE FALSE")
