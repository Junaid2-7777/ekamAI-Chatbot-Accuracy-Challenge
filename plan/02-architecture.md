# Architecture for one defensible reply at a time

**Design decision.** Use Python, FastAPI, strict Pydantic response models, one asynchronous Uvicorn worker, Psycopg 3 with a small pool per source, HTTPX for Adaption Labs and a Postgres-backed integration suite with an independent test driver. Keep one deployable service. All proposed names below describe future components. Nothing here constitutes a running implementation.

There are three trust boundaries. The public caller supplies arbitrary strings. The database can contain confusing or private information. The model interprets language and may return an invalid result. None gets to choose unrestricted SQL, outbound traffic or what a customer is entitled to see. See [the contract](../docs/02-contract.md), [engineering evidence](../docs/research/11-postgres-and-operations.md) and [provider review](../docs/07-adaption-labs.md).

## Request flow

```mermaid
flowchart TD
    C["POST /connect"] --> V["Check URL, destination, TLS and capacity"]
    V --> D["Discover permitted structural metadata"]
    D --> R["Volatile source registry"]
    U["POST /chat"] --> K["Check source and serialize this session"]
    R --> K
    K --> L["Classify safety, protect spans and parse locally"]
    L -->|eligible language only| A["Adaption Labs"]
    A -->|validated slot choices| M["Apply edits to user constraints"]
    L -->|local path| M
    M --> B["Rank candidate roles and paths locally"]
    R --> B
    B --> Q["One read-only snapshot for probes, bindings and checks"]
    Q --> F["Check coverage, grain, dates and claims"]
    F -->|complete| T["Render supported facts"]
    L -->|requires a person| H["Polite handoff"]
    F -->|unresolved| H
    T --> Z["Strict JSON response"]
    H --> Z
```

**Crucial direction of information.** The model request is produced by a pure transformation of the present utterance and a fixed language vocabulary. It cannot receive the registry, source or session IDs, a prior answer, database-derived vocabulary, a query outcome, a policy, a tool or an error. Session lookup may check that a handle exists before billing. The outbound text and eligibility decision must be independent of source contents. All downstream resolution is local.

## Proposed components and contracts

| Component | Receives | Must return or enforce | Highest-value test |
|---|---|---|---|
| `api` | JSON POST, request start time | Exact single response object and deadline. No extra metadata. | Hit the real HTTPS origin with a client that rejects redirects, non-200 and wrong types. |
| `sources` | Validated connection parameters | Restricted pool and source-specific structural graph under a random handle | Same DB URL connected twice yields two isolated handles. A failed registration leaves no live pool. |
| `catalog` | Permitted metadata | Qualified relation and field identities, types, keys, candidate roles and edge confidence | Discovered composite edges preserve both parts. Unavailable metadata makes an edge uncertain. |
| `language` | Current message | Protected ordered spans, local intent, explicit negations, quantity/unit pairs, slot edits | Two identifiers differing only by a leading zero remain distinct. |
| `adaption` | Validated tokens from a fixed outbound alphabet | Optional allowed operation and marker references, bounded by time and budget | A changed database with the same current message produces identical model input or no call in both cases. |
| `dialogue` | New intent plus previous user constraints | Updated frame with provenance for inherited, added, removed and replaced requests | Preserve the order across a question about its items. Drop the branch on a scope expansion. |
| `resolve` | Current frame, authorized graph, bounded local probes | Candidate roles and entities with conflicts, completeness and confidence reasons | Exact inactive match beats fuzzy substitution with a different active item. |
| `compile` | Checked typed plan and authorized identifier map | Approved read operations, bound values, predicted output grain and limits | No user text or model output can become a raw SQL fragment. |
| `execute` | One source, plan and remaining time | Scoped results and coverage facts in one consistent request snapshot | A later turn sees an updated value. A timed-out query leaves the next request clean. |
| `policy` | Local rule rows and the current fact set | Applicable conditions, exceptions, outcome or named missing prerequisite | Sale, service tier or timing exceptions override a broader applicable rule only when supported. |
| `verify` | Proposed answer facts, source evidence and requested scope | Accepted fact list or specific rejection reason | Reject a real amount belonging to the wrong entity, event or currency. |
| `render` | Verified facts or handoff reason | Short plain customer reply and strict boolean | All tied choices or an honest scope statement fit safely. No private note or unverified clause appears. |
| `evaluation` | Owned practice or synthetic sources in a separate test process | Paired turn results, points, first fault and performance | Disabling it in production removes all test traces and answer keys from the service. |

Use plain typed records and pure transformations for language edits, policy interpretation and arithmetic. Dependency versions and checksums must be pinned when implemented. Keep the organizer pack, experiments, test fixtures and evaluation labels out of the container via a positive build-file list. Never search the public documentation or sample answers at runtime.

## Data lifetime

| Scope | Minimum necessary state | Never keep here |
|---|---|---|
| Build artifact | Original code, generic language vocabulary, tested configuration defaults, optional reviewed local weights and their notices | Pack, case names, response keys, scoring content, tokens, fixture lookup maps |
| Source lifetime in memory | Unpredictable handle, validated connection material needed to reopen authorized sockets, pool, structural metadata and role descriptions derived only from structure | Customer records, sampled row dictionaries, persistent vectors, policy bodies, per-table value profiles, completed answers |
| Session lifetime in memory | Exact `(source_id, session_id)` key and the minimum user-provided referents, filters, operations and ordering edits needed for a follow-up. Preserve an agreed clock expression only when supplied by the user. | Full transcripts, assistant text, results, resolved database IDs, prior customer records or sample values supplied by the database |
| Active request | Locally protected input spans, bound arguments, query results, evidence and response buffer, discarded when done | Cross-source caches, durable data, automatic retries after the response has left |
| Operational telemetry | Coarse service health, aggregate timing, request/error class counts where permitted | Raw URL, headers, SQL, rows, derived values or hashes, exception bodies, source/session labels, customer text, model input/output |

B2 permits retaining what is needed to handle a connection. B3 prohibits storing, logging or exporting scoring data. This plan uses volatile structural state and user constraints to reconcile them. If the organizer clarifies further, apply it before freeze. Never use a memory-only result cache as a loophole. Never persist credential or schema maps to survive a crash.

## Connect lifecycle

1. Start the absolute deadline before body parsing. Accept a strict `db_url` string. For legitimate requests the URL is a PostgreSQL connection URI. Apply the destination and option policy **before dialing**. Check a bounded queue. Avoid shell commands or subprocess clients.
2. Obtain a small, restricted connection pool with one initial verified connection. Use the supplied role. Discover structural metadata in set-oriented, qualified catalog reads. Perform one bounded health read. No model call or full data scan.
3. Build a structural graph under a fresh source identifier, never overwriting a previous one. Require a usable connection and at least one supported business relation. Publish atomically only after checks. Close partial resources on failure or cancellation.
4. Respond with just `source_id`. No host echo, connection URL or generic success handle when acquisition failed. The contest defines valid requests only. A genuinely invalid or prohibited URL gets a sanitized failure response according to a documented local policy. Count any valid connection failure as a release defect.

## Turn lifecycle

1. Establish an outer deadline, resolve the source and acquire the relevant session lock. Different sessions proceed concurrently. Validate body types exactly. A source missing after restart must never fall through to another.
2. Classify private, disputed or action requests. Resolve high-risk pronouns locally before substantive access. Skip any uncertain external call. For eligible language, prepare the closed representation, apply the best validated interpretation or use the local parse.
3. Apply edits to the most recent compatible user-supplied frame. Keep original span provenance locally. Ensure a failed or ambiguous turn cannot silently corrupt the last useful request. Let an explicit new topic supersede an old frame. A blocked or disputed topic change clears dependent private references immediately. Never store its prohibited target. A subsequent fragment about an address cannot fall back to the last valid personal record.
4. Rank role and path candidates without rows, acquire a scoped database connection, then run value probes, authorized fact reads, policy resolution and targeted cross-checks in the same short read-only snapshot. No connection remains checked out while waiting on an external model.
5. Either produce supported claims or return a reasoned handoff. End the transaction, release the connection, enforce the exact output contract, and update only allowed user context. Discard temporary rows and evidence even on failure. On cancellation, roll back or discard the connection. No background retry should change a completed turn.

### Example of a trace the developer can inspect on fictional data

A customer asks about the last successful payment on East A07 and then asks how many seats it has. Use the [subscription fixture](../docs/research/12-transfer-experiments.md). This trace stays inside local test output.

| Stage | First turn | Follow-up |
|---|---|---|
| User constraints | Branch East, reference A07, paid state, most recent payment | Keep East and A07, replace the measure, remove payment-only ranking |
| Binding | Both branch and ref, successful state, payment instant, paid amount, unit | Membership's present seat count |
| Check | Latest complete payment is bill 2. The later invoice is pending. The identical West reference is outside scope. | One fully qualified membership. If the fixture owner changed seats after turn one, query the updated value. |
| Response | “The last payment for East A07 was ₹891.25 on 16 December 2026.” | “East A07 has seven seats.” after mutation, or four before it. |
| Retained | User-provided branch, code and request structure | Same referent with the new operation. No bill number, amount, day or seat count cached. |

**Hard follow-up.** If the user says “the second one”, retain only the prior user-defined search and ordering, then repeat it with a deterministic tie-break. A recalculated list can change. When a stable referent cannot be established, ask which one where permitted or refer. A prior assistant-introduced colour, store or date must not become a hidden user constraint.

## Why this path

A free-form remote SQL generator would need a representation of the hidden source and could produce unsafe or uncheckable statements. A rules-only mapper is brittle on synonyms and short mixed-language questions. Here the remote model handles eligible language ambiguity, the local resolver handles source-specific meanings, and verification is deterministic. The design deliberately risks some missed answers on opaque schemas or complex prose. Measure the lost points directly. Any expansion of supported logic should come with a failing case and a second case it must leave unchanged.
