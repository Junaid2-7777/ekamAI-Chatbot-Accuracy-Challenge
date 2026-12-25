# Running the support service

For the entrant and authorized reviewers. The [project license](../LICENSE) describes the permitted use. See the [submission requirements](../docs/01-event.md) before using any organizer material.

## Exercise both routes on an isolated database

Use CPython 3.13, uv and a local PostgreSQL server distribution. No running database, hosted account, Docker daemon or model key is needed. The reference Windows run uses PostgreSQL 18.6. Run as an ordinary user, with room in the system temporary directory. Add the PostgreSQL binary directory to PATH or set `PGBIN` to the directory containing `initdb`, `pg_ctl` and `postgres`.

From the repository root run

```sh
uv sync --frozen
uv run --frozen python -m evaluation.run development --show all
uv run --frozen python -m evaluation.run language --seed 411 --workers 8
uv run --frozen python -m evaluation.load
uv run --frozen pytest -q
```

The first replay creates a temporary SCRAM-authenticated cluster, makes four businesses under separate roles, starts the service from an isolated copy and exercises the actual HTTP boundary. Watch for the status, timing, score, group and missed-turn summaries. The load matrix tests the mechanics of isolation, concurrency and latency. Its repeated turns do not grow the accuracy denominator. For a short rehearsal use `python -m evaluation.load --quick` inside the environment. See [scoring](../evaluation/scoring.py) for the local checks and [the evaluation design](../plan/06-evaluation.md) for their limits.

To include the practice suites, place the original ZIP obtained through the [registered round](../docs/01-event.md) in the repository root alongside `pyproject.toml`. Run `uv run --frozen pytest -q tests/test_practice.py tests/test_practice_mutations.py`. The loader verifies the [recorded fingerprints](../docs/02-contract.md) and agreement of both case files. Missing or different packs are skipped. The untouched data and changed fixtures have separate tests. Do not commit the archive or transcripts.

## Run a single worker

```sh
uv run --frozen python -m support
```

This listens on loopback port 8000. Optional environment variables are `BIND`, `PORT` and `SERVICE_UNTIL` (ISO 8601 with time zone). POST JSON to [the two routes](../docs/02-contract.md). There is no browser home page. Use a private client that reads its dedicated read-only database URL without printing it. Treat `source_id` as a secret and use the same `session_id` only for turns within the same conversation. Never send an administrator credential.

- A source must have a single public DNS name or address, an explicit database and credentials, and verified TLS on port 5432, 6432 or 6543. Percent-encode special characters. See the [connection parser](../support/network.py) for the supported options. Only the isolated test harness injects a loopback database.
- Per worker there are 12 physical sockets across all sources, at most three checked out per source, and up to 48 registered sources with 2,048 sessions each. The process closes idle sockets after 90 seconds. A restart of the standalone process discards all registrations. Turn off reload, access logs, body capture and request tracing. Keep secrets out of URLs used to invoke the API itself.
- The service does not authenticate customers. Give it access only to information suitable for the contest. Reference-based checks and refusal of third-party questions do not establish identity. A chat can explain a policy or report a recorded event. It cannot issue refunds, place orders or modify accounts.

## Hosted deployment

`uv run --frozen python -m evaluation.package --export NEW_DIRECTORY` exports the committed Git tree through a positive file list. The JSON report includes the commit and SHA-256 of each file. Use a new directory for each build. No credentials, research, practice data, tests or model adapter go into the bundle. Verify the uploaded bytes against the manifest before testing the live alias. Never upload an entire working directory.

The hosted [ASGI entry](../main.py) uses Vercel's regional ephemeral cache and requires a separate 32-byte random `SESSION_SEAL_KEY` encoded as unpadded URL-safe Base64. Supply it as a sensitive deployment secret. No key is included in Git or the standalone worker. Changing it invalidates existing registrations. A cold worker checks a sealed source handle, reconnects under the original role and discovers structure again. Only encrypted user constraints use the session cache. It can evict entries. Wait for each turn to finish before sending the next. See the [decision log](../plan/10-build-log.md) for measured limitations, the fixed service window and the difference between local and public results.

## Adaption Labs experiments

`uv run --frozen python -m evaluation.adaption` runs 24 synthetic regressions locally. For a live model comparison, create an ignored `.env` from [the example](../.env.example) if absent. Set `ADAPTION_API_KEY` there and add `--live` to the command. That comparison can use paid credits. The experiment projects a small vocabulary of markers. No database results, handles, raw chat text or customer records are included. The deployed service answers locally regardless of the developer's key.

## Further checks

```sh
uv run --frozen ruff check support tests evaluation
uv run --frozen ruff format --check support tests evaluation
uv run --frozen python -W error -m compileall -q -f support tests evaluation
git diff --check
```

See [the dependency inventory](dependencies.md), [development evidence](../plan/10-build-log.md) and [failure rehearsals](../plan/07-operations.md).
