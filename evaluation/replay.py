"""Local wire and consistency check. This does not grade semantic accuracy."""

import json
import re
import time

import httpx

from evaluation.http import connect, server
from evaluation.postgres import cluster
from evaluation.practice import load, pack_path
from evaluation.scoring import make, schedule, summary


def turns(examples):
    # The restricted wording and prices stay in the owner's local archive.
    # Key numbers are a cross-check only. A full review must still compare
    # exact subjects, field meanings, implications, units and qualifications.
    for item in examples:
        key = re.sub(r"(?<=\d),(?=\d)", "", item["expected_answer"])
        facts = [rf"\b{v}\b" for v in re.findall(r"\b\d{3,}\b", key)]
        yield make(str(item["no"]), item["session_id"], item["message"], *facts, handoff=item["handoff"])


def check(client, db, examples):
    cases = list(turns(examples))
    start = time.perf_counter()
    source = connect(client, db)
    report = {"connect_ms": round((time.perf_counter() - start) * 1000, 1), "runs": []}
    baseline = None
    for seed, workers in ((370, 1), (502, 6)):
        results = schedule(client, source, cases, seed=seed, workers=workers, prefix=f"{seed}.")
        stats = summary(results)
        report["runs"].append(
            dict(
                seed=seed,
                workers=workers,
                turns=len(cases),
                sessions=stats["sessions"],
                wire_errors=stats["errors"],
                checks_missed=stats["misses"],
                p50_ms=stats["p50_ms"],
                p95_ms=stats["p95_ms"],
                max_ms=stats["max_ms"],
            )
        )
        bodies = [r.body for r in results]
        if baseline is None:
            baseline = bodies
        else:
            report["identical_replies"] = baseline == bodies
    return report


def passed(report):
    return report["identical_replies"] and all(
        not r["wire_errors"] and not r["checks_missed"] for r in report["runs"]
    )


def main():
    if pack_path() is None:
        raise SystemExit("Place the unmodified organizer practice ZIP in the project root first.")
    with (
        cluster() as pg,
        server(pg.port) as app,
        httpx.Client(base_url=app.origin, trust_env=False, timeout=60) as client,
    ):
        db = pg.database()
        report = check(client, db, load(db))
        if app.log.stat().st_size:
            raise SystemExit("Unexpected runtime diagnostic output.")
        print(json.dumps(report))
        print(
            "Checks cover the HTTP contract, handoffs, selected numbers and repeatability. Review meaning separately."
        )
        if not passed(report):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
