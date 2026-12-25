# Decisions during implementation

The earlier documents record the design and targets. Use this log for changes made while testing. Measurements are local unless explicitly identified otherwise.

## 25 December 2026

- The registered ZIP matches the recorded SHA-256. The private loader reconciles both question files and all eight tables in an isolated PostgreSQL 18.6 cluster. The restricted role has SELECT alone. A separate owner loads and changes fixtures. All tests use independent credentials per source.
- Before language or answer tuning, reserve two independent groups of three synthetic businesses. Each has 84 sessions and 120 turns, including 24 required referrals. Adaption generated fictional structured data from six different broad topics and separate question batches. The private manifest pins the actual files in advance. This replaces drawing random rows after the code lock. Question counts and shape are checked automatically. **Review generated labels against the data after locking the candidate.** A fresh source of errors is an incorrect synthetic label. Do not hide an ambiguous case, conflate the second group with the first, change the test to suit the app, or call these organizer scores.
- Use Psycopg directly with one shared socket budget across source-specific pools. Allocating independent background pools for each handle would let idle sockets exceed that budget. Test actual concurrent connects, a terminated backend, a lock timeout and registration survival with all sockets retired. Local test connections use an explicitly injected, single-port loopback transport, unavailable to public callers.
- Keep the complete authorized graph on small sources. Use quoted, typed projections with row, field and byte limits. Materialize only request-local evidence. Model relationships with their ordered keys and apply small joins locally to avoid multiplying headers, conflating ambiguous paths or scanning unrelated private data. Validate declared and inferred paths. A result crossing the cap cannot prove a negative.
- Both initial provider candidates exhausted a 300-token cap on the first synthetic smoke check. Include an explicit reasoning setting in comparisons. Require a completed, locally validated result even on HTTP 200. The local path remains the baseline. No authorization to export hidden database facts is inferred from the provider allowance.
- The organizer's date for the practice snapshot exists only in the separate workbook instructions. Use the source's own explicit clock when provided. Otherwise make the date basis of time-sensitive conclusions visible, using expiry dates and conditional language when appropriate. Keep any clock-assisted comparison separate.

See [evaluation](06-evaluation.md), [operations](07-operations.md) and [the release record](09-release-record.md).

## Development checkpoints

- Private fixture manifest v2 SHA-256 `4b98a21afb4d988406066fe89103b17f0fc59d60307dd06287b02d5c9118fd5e`. The two groups stay separate and unexamined while tuning on P, L, X and D.
- All 30 P turns passed two local replays against the private assertions and review, including 5 referrals. All 61 determinate L turns passed and all 29 complete pairs agreed. Treat both as development results. The first D run scored 18/108. After adding inventory, capacity, historical payments, library copies, shipment dates and procedure handling, D passed both interleavings (48 facts, 12 referrals, 108/108). The venue follow-up regression in L from interpreting “hour” as opening hours was caught by replay and corrected.
- X tests exercise changed seats and last paid events under composite keys, the first and last local minute and tied fares, missing currency and time basis, zero vs null vs missing cells, undeclared edges, mixed-case labels and prices with a missing competitor. Additional negative controls change stored events, fees, deposits, and checkout status. These are separate from chat points.
