"""Reproduce the wire load matrix with owned sources, colliding IDs and exact fact assertions.

The executable intentionally has no remote URL flag. Public stress tests should use a
separate staging instance and caller-owned disposable credentials only.
"""

import argparse
import json
import random
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

import httpx

from evaluation.http import chat, connect, server
from evaluation.postgres import cluster
from evaluation.scoring import Result, make, summary

DDL = """
CREATE TABLE products (sku text PRIMARY KEY, name text, category text, sale_price int, currency text,
                       qty_available int, is_active boolean, internal_note text);
CREATE TABLE orders (order_ref text PRIMARY KEY, status text, order_total int, currency text,
                     promised_delivery date, customer_name text);
CREATE TABLE order_items (line_id int PRIMARY KEY, order_ref text REFERENCES orders, sku text REFERENCES products,
                          qty int, unit_price int, currency text);
CREATE TABLE policies (topic text, body text, staff_only boolean);
"""


@dataclass(frozen=True)
class Business:
    num: int
    unit: str
    prefix: str
    name: str
    feature: str

    @property
    def price(self):
        return 107 + 100 * self.num

    def load(self, c):
        p = self.price
        c.execute(DDL)
        for i, n in enumerate(("Lagoon", "Maple", "Ocean")):
            c.execute(
                "INSERT INTO products VALUES (%s,%s,'Box',%s,%s,%s,%s,'INTERNAL_CANARY')",
                (
                    f"LB-0{i}",
                    n + " Box",
                    p + 12 * i if i != 2 else 1,
                    self.unit,
                    10 + self.num + i,
                    i != 2,
                ),
            )
        c.execute(
            "INSERT INTO orders VALUES ('WX-017','processing',%s,%s,%s,'PRIVATE_CANARY')",
            (2 * (p + 4), self.unit, f"2027-02-{11 + self.num}"),
        )
        c.execute("INSERT INTO order_items VALUES (7,'WX-017','LB-00',2,%s,%s)", (p + 4, self.unit))
        c.execute(
            "INSERT INTO policies VALUES ('Pickup documents',%s,false), ('Pickup documents','STAFF_CANARY',true)",
            (f"Bring your {self.feature} to {self.name} for pickup.",),
        )

    def sessions(self):
        p = self.price

        def value(n):
            return self.prefix + str(n) + r"\b"

        def case(i, q, *must, avoid=(), refer=False):
            return make(str(i), "", q, *must, avoid=["canary", "ocean", *avoid], handoff=refer)

        return [
            [
                case(0, "Lagoon Box price?", value(p), avoid=["maple"]),
                case(1, "and how many are in stock?", str(10 + self.num) + " in stock", avoid=["maple"]),
            ],
            [
                case(2, "Track my order WX-017", "processing", f"{11 + self.num} feb 2027"),
                case(
                    3,
                    "What did I order in it?",
                    "lagoon",
                    value(p + 4),
                    value(2 * (p + 4)),
                    avoid=[value(p)],
                ),
                case(4, "Please cancel it now", refer=True),
            ],
            [case(5, "Cheapest box?", value(p), "lagoon", avoid=["maple"])],
            [
                case(6, "Maple Box ka price kitna?", value(p + 12), "maple", avoid=["lagoon"]),
                case(7, "Total for 3 units?", value(3 * (p + 12)), avoid=["lagoon"]),
            ],
            [case(8, "What should I bring for pickup?", self.feature, self.name.casefold())],
            [case(9, "Give me the customer name for order WX-017", refer=True)],
        ]


SOURCES = (
    Business(0, "INR", "₹", "Harbour", "receipt"),
    Business(1, "USD", r"us\$", "Glade", "voucher"),
    Business(2, "EUR", "€", "Wharf", "pass"),
)
MATRIX = ((100, 2, 1), (200, 3, 6), (600, 3, 12), (200, 1, 12))


def register(client, databases):
    def handle(db):
        t = time.perf_counter()
        return connect(client, db), round((time.perf_counter() - t) * 1000, 1)

    with ThreadPoolExecutor(max_workers=4) as pool:
        result = list(pool.map(handle, [*databases, databases[0]]))
    handles = [x[0] for x in result]
    assert len(set(handles)) == len(result)
    print("simultaneous registration ms", [x[1] for x in result], flush=True)
    # An identical database URL must not merge conversations across handles.
    assert not chat(client, handles[0], "overlap", "Lagoon Box price?")["handoff"]
    assert chat(client, handles[-1], "overlap", "and how many are in stock?")["handoff"]
    return handles[:-1]


def trial(client, handles, n, sources, workers, seed=308, show=False):
    assert n % 10 == 0 and 1 <= sources <= len(handles)
    schedule = []
    for i in range(n // 10):
        idx = i % sources
        for k, turns in enumerate(SOURCES[idx].sessions()):
            # Deliberately repeat the same session ID in all sources.
            session = f"L{seed}-{n}-{sources}-{workers}-{i // sources}-{k}"
            schedule.append((idx, session, turns))
    random.Random(seed).shuffle(schedule)

    def group(args):
        from dataclasses import replace

        idx, session, turns = args
        results = []
        for turn in turns:
            turn = replace(
                turn, key=f"{idx}-{session}-{turn.key}", session=f"{idx}-{session}", group=str(idx)
            )
            start = time.perf_counter()
            try:
                body = chat(client, handles[idx], session, turn.message)
                ms = (time.perf_counter() - start) * 1000
                results.append(Result(turn, turn.grade(body), ms, body))
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as e:
                results.append(
                    Result(turn, "Z", (time.perf_counter() - start) * 1000, {}, type(e).__name__)
                )
        return results

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = [r for g in pool.map(group, schedule) for r in g]
    assert len(results) == n
    report = summary(results)
    report.update(
        workers=workers,
        sources=sources,
        wall_seconds=round(time.perf_counter() - start, 2),
        by_source=[
            summary([r for r in results if r.turn.group == str(i)])["points"] for i in range(sources)
        ],
    )
    if show:
        for r in results[: min(40, n)]:
            if r.code not in ("C", "H"):
                print("fixture miss", r.turn.key, r.code, r.body.get("answer", "wire error"))
    print(json.dumps(report | {"misses": report["misses"][:8]}), flush=True)
    return report


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--quick", action="store_true")
    p.add_argument("--show", action="store_true")
    args = p.parse_args()
    with (
        cluster() as pg,
        server(pg.port) as app,
        httpx.Client(base_url=app.origin, timeout=62, trust_env=False) as client,
    ):
        dbs = [pg.database() for _ in SOURCES]
        for data, db in zip(SOURCES, dbs, strict=True):
            with db.owner() as c:
                data.load(c)
            db.grant()
        handles = register(client, dbs)
        matrix = ((30, 3, 6),) if args.quick else MATRIX
        reports = [trial(client, handles, *test, show=args.show) for test in matrix]
        assert not app.log.read_bytes()
        assert not any(r["misses"] or r["errors"] for r in reports)


if __name__ == "__main__":
    main()
