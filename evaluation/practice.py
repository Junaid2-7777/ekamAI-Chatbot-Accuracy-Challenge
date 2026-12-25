"""Load only the verified organizer distribution into a fresh test database."""

import hashlib
import json
from datetime import date, datetime, timedelta
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import openpyxl
from psycopg import sql

from evaluation.postgres import Database

PACK_SHA256 = "7127f6e209ad6ec759ff29c013e4ae00a4be535251787befdc4a298aa31d10c8"
SIZES = dict(
    stores=8,
    products=54,
    variants=226,
    stock=1808,
    customers=700,
    orders=1800,
    order_items=3024,
    policies=6,
)


def pack_path() -> Path | None:
    for archive in Path.cwd().glob("*.zip"):
        if (
            archive.stat().st_size == 276_913
            and hashlib.sha256(archive.read_bytes()).hexdigest() == PACK_SHA256
        ):
            return archive
    return None


def load(db: Database, path: Path | None = None) -> list[dict]:
    path = path or pack_path()
    if path is None:
        raise FileNotFoundError("Place the registered practice ZIP in the repository root.")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != PACK_SHA256:
        raise ValueError("Unrecognized organizer archive. Review DDL and fingerprints before use.")
    with ZipFile(BytesIO(data)) as pack:
        cases = json.loads(pack.read("practice_examples.json"))
        workbook = openpyxl.load_workbook(BytesIO(pack.read("practice_examples.xlsx")), read_only=True)
        records = iter(workbook["examples"].values)
        headers = next(records)
        if [dict(zip(headers, row, strict=True)) for row in records] != cases or len(cases) != 30:
            raise ValueError("Practice examples disagree")
        workbook.close()
        wb = openpyxl.load_workbook(BytesIO(pack.read("grihasta_practice_data.xlsx")), read_only=True)
        with db.owner() as con:
            con.execute(pack.read("practice_schema.sql").decode("utf8"))
            for name, size in SIZES.items():
                table = sql.Identifier(name)
                rows = iter(wb[name].values)
                description = con.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(table)).description
                if tuple(c.name for c in description) != next(rows):
                    raise ValueError(f"Column mismatch in {name}")
                with con.cursor().copy(sql.SQL("COPY {} FROM STDIN").format(table)) as copy:
                    for row in rows:
                        values = []
                        for col, value in zip(description, row, strict=True):
                            if col.type_code == 1082 and value is not None:
                                if isinstance(value, datetime):
                                    value = value.date()
                                elif isinstance(value, int):
                                    value = date(1899, 12, 30) + timedelta(days=value)
                            values.append(value)
                        copy.write_row(values)
                n = con.execute(sql.SQL("SELECT count(*) FROM {}").format(table)).fetchone()[0]
                if n != size:
                    raise ValueError(f"Missing rows in {name}")
            audit = con.execute("""
              WITH lines AS (SELECT order_id, sum(qty * unit_price) AS extended
                             FROM order_items GROUP BY order_id)
              SELECT count(*) FILTER (WHERE extended IS DISTINCT FROM order_total), sum(order_total)
              FROM orders LEFT JOIN lines USING(order_id)
            """).fetchone()
            if audit != (0, 180218539):
                raise ValueError("Order total reconciliation failed")
        wb.close()
    db.grant()
    return cases
