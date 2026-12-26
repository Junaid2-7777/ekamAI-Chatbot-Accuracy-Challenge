# Running and checking the support API

The public entry is an API. The root path does not serve a page. The [wire contract](02-contract.md) distinguishes the event requirements from implementation choices. These notes are for the owner and authorized evaluators under the [repository license](../LICENSE).

Compare your results with the [measured scorecard](10-benchmarks.md) and [aggregate JSON](benchmarks.json). The scorecard separates known fixtures, first attempts on unseen schemas and repeated load tests.

## Local verification

Use a normal, non-root account with uv, Python 3.13 and PostgreSQL server tools. The test harness needs `initdb`, `postgres` and `pg_ctl`. It checks `PGBIN`, the executable search path, default Windows installation directories and `pg_config --bindir`. A psql client alone is insufficient. Set `PGBIN` to the directory containing the server tools when discovery fails. Run from the repository root.

```sh
uv sync --frozen
uv run ruff format --check support evaluation tests
uv run ruff check support evaluation tests
uv run pytest -q -m "not postgres"
uv run pytest -q
```

The full suite starts temporary local clusters, loads synthetic databases, grants a separate reader access and calls a real HTTP server. It can take several minutes. The loopback exception is injected only for the ephemeral fixture port. It is unavailable through an API request or an environment flag. No external database or provider key is needed.

| Command | What to inspect |
|---|---|
| `uv run python -m evaluation.run development --seed 1207 --workers 6` | Four business reports, whole-session results, errors and the combined score out of 108 |
| `uv run python -m evaluation.run language --seed 1207 --workers 6` | Final-turn score out of 114 and the 29 determinate pairs. The other three pairs probe ambiguity |
| `uv run python -m evaluation.load --quick` | Thirty interleaved synthetic calls against three sources |
| `uv run python -m evaluation.load` | Larger repeat and contention tests, including 600 scheduled turns |
| `uv run python -m evaluation.adaption` | Local interpretation on the synthetic provider comparison |

The first two commands print a report. Inspect the errors, missed checks and coverage as well as the point totals. The load test fails if there are missed checks or wire errors. A fixture pass cannot establish the score on a different schema.

### Organizer practice pack

Authorized participants can place their unmodified practice ZIP in the repository root. Leave it zipped. The loader verifies the digest, checks both versions of the question set, validates all eight table sizes and reconciles order totals. A different archive is never run automatically.

```sh
uv run python -m evaluation.replay
uv run pytest -q -m practice
```

The replay uses one registration and two schedules with distinct session prefixes. It checks response structure, timing, flags, selected numbers and reproducibility. It prints aggregate diagnostics and missed case numbers without transcripts. A semantic review must also check subjects, relationships, conditions, units, dates and all additional claims against the supplied key and database. The [evaluation protocol](../plan/06-evaluation.md) describes how to score those reviews. Keep the pack, detailed keys and transcripts private. The regular test suite skips practice tests when the verified archive is absent.

### Optional language experiment

Create a local `.env` only if absent. The variable name is `ADAPTION_API_KEY`. Use [.env.example](../.env.example) as the template. The only hosted-model comparison is opt-in with `uv run python -m evaluation.adaption --live`. It makes billable requests using a restricted representation of original synthetic cases. Provider suggestions must survive validation and the evidence checks. Compare actual answers and failure paths. The public runtime package excludes this adapter and requires no Adaption key.

## Serving a source

Run `uv run python -m support` for a single local worker on `127.0.0.1:8000`. The local process keeps opaque source registrations and conversation state in memory. Restarting it loses both. `BIND` and `PORT` control the listen socket. Local verification above runs its own isolated server.

1. Send a JSON object with one string field, `db_url`, to `POST /connect`. Use a disposable public PostgreSQL database that you control, a restricted reader and valid TLS. The server checks public destination addresses, pins the connection address and verifies the hostname. It accepts ports 5432, 6432 and 6543. Unknown connection options or unusable schemas can be rejected.
2. Treat the returned `source_id` as a private credential. Keep it out of screenshots, shell history, logs and version control. Use a different unpredictable session ID for each customer. Send messages in order within a session.
3. Call `POST /chat` with the exact fields shown below. Use the returned handle in place of the placeholder. The question and response here illustrate the format on a fictional shop.

```json
{"source_id":"<private handle>","session_id":"<session>","message":"Is the green mug in stock?"}
```

```json
{"answer":"Green Mug has 3 in stock at North Market.","handoff":false}
```

Both endpoints require JSON. The service uses internal budgets of 52 seconds for registration and 24 seconds for chat, leaving transport margin. The body limit is 32 KiB. A normal handoff is a successful chat response. Non-success HTTP status codes are transport or request failures. A handoff performs no side effect.

### Production package

`uv run python -m evaluation.package --revision HEAD` reads the committed runtime directly from Git and prints the revision, per-file hashes and manifest digest. Add `--export path` to write only those files into a new directory. Do not deploy the whole checkout. Use the ASGI entry in [main.py](../main.py), a sensitive `SESSION_SEAL_KEY` containing 32 random bytes in URL-safe base64, and the same timezone-aware `SERVICE_UNTIL` on every worker. The default cutoff is the end of 4 January 2027 in India. Rotating the key or changing the cutoff invalidates outstanding source handles.

The hosted source handle authenticates and encrypts validated connection parameters. A replacement worker must reconnect to the original database and inspect it again. An encrypted regional cache holds user selectors and session versions until eviction or the cutoff. Query results, rows, chats, raw database URLs and source-to-credential lookup tables are excluded from that cache. The application disables request logging. Treat provider infrastructure separately. Retention, permissions, egress and availability still matter. Cache eviction, delays between workers, expired credentials, restrictive database grants and oversized catalogs can prevent an answer.

For operations see the [runbook](../plan/07-operations.md) and [implementation log](../plan/10-build-log.md). Verify the exact public deployment on owned sources. Do not direct experiments at organizer scoring databases.
