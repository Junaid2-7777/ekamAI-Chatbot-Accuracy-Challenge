"""Run an independent client against an isolated copy of the API on owned test inputs."""

import argparse
import json

import httpx

from evaluation import development, language
from evaluation.http import connect, server
from evaluation.postgres import cluster
from evaluation.scoring import schedule, summary


def run_module(module, pg, client, seed=97, workers=4, show="misses"):
    all_results = []
    for key in module.SCHEMAS:
        db = module.load(pg, key)
        cases = module.turns(key)
        h = connect(client, db)
        results = schedule(client, h, cases, seed=seed, prefix=f"demo{seed}-", workers=workers)
        print(key, json.dumps(summary(results)), flush=True)
        for r in results:
            if show == "all" or (show == "misses" and r.code not in "CH" and r.turn.group != "context"):
                print(
                    r.turn.key,
                    r.code if r.turn.handoff is not None else "?",
                    r.body.get("answer", "[wire]"),
                )
        all_results.extend(results)
    print("combined", json.dumps(summary(all_results)), flush=True)
    if module is language:
        pairs = [k for k, (_, a, b) in language.PAIRS.items() if "U" not in a and "U" not in b]
        print(
            "fully correct pairs",
            sum(all(r.code in "CH" for r in all_results if r.turn.group == key) for key in pairs),
            "/",
            len(pairs),
        )
    return all_results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=["language", "development"])
    parser.add_argument("--show", choices=["misses", "all", "none"], default="misses")
    parser.add_argument("--seed", type=int, default=97)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    with (
        cluster() as pg,
        server(pg.port) as app,
        httpx.Client(base_url=app.origin, trust_env=False, timeout=60) as client,
    ):
        run_module(
            language if args.suite == "language" else development,
            pg,
            client,
            args.seed,
            args.workers,
            args.show,
        )
        if app.log.read_bytes():
            raise RuntimeError("The worker wrote diagnostic output.")


if __name__ == "__main__":
    main()
