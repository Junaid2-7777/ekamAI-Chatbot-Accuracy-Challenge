# Private release record template

Copy this blank form into an ignored location for each candidate. Fill it only with results from owned practice and synthetic testing. Keep the completed record, seeds and submission receipts outside public Git. Do not enter secrets, source handles, raw customer messages, scoring facts or transcripts here. An empty box means the check is unverified. See [evaluation rules](06-evaluation.md), [operations](07-operations.md) and [submission](08-submission-and-walkthrough.md).

## Identify the candidate

| Field | Record |
|---|---|
| Time in IST and UTC, reviewer | |
| Source SHA, pushed SHA, runtime source SHA | |
| Artifact digest, dependency lock, non-secret config revision | |
| Previous clean candidate and last safe pre-freeze fallback | |
| Host, process count, deployment time and observed uptime on this build | |
| Provider model ID, shutdown check, synthetic-only or runtime, approved credit cap | |
| Test manifest digest, schema versions, session shuffle and holdout exposure status | |
| Single change under test and expected effect | |

## Record observed outcomes

Use `C` for supported successes, `H` for correct handoffs, `Z` for zeroes and `F` for fabrications. `U` is the number requiring a handoff. Verify `C + H + Z + F = N` and `C ≤ N − U`, `H ≤ U`. The score is `2C + H − 3F`. Reclassify any unsupported extra claim as a fabrication for the pessimistic score. Count the turn once.

| Suite | N | U | C | H | Z | F | Score | Pessimistic | Ceiling |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| P · untouched practice | 30 | 5 | | | | | | | 55 |
| L · final branches | 61 | 8 | | | | | | | 114 |
| D · development | 60 | 12 | | | | | | | 108 |
| H · business 1 | 40 | 8 | | | | | | | 72 |
| H · business 2 | 40 | 8 | | | | | | | 72 |
| H · business 3 | 40 | 8 | | | | | | | 72 |
| H · combined | 120 | 24 | | | | | | | 216 |

If using the reduced holdout, replace H with two 20-turn rows and a 40-turn total. Record “reduced” prominently. Never combine rehearsals, adjudication retries, clock-assisted clones or repeated load tests with the untouched score. Keep a separate per-business breakdown for D. Never open H to settle a development tie.

| Other evidence | Record observed value and denominator |
|---|---|
| Answerable success, required handoff recall, handoff precision | |
| Whole-session success, complete sets, missing or extra claims | |
| L pairs both correct out of 29, unsafe guesses out of three ambiguity probes | |
| Changed-value and invariance tests, isolation, privacy canaries | |
| Adaption eligible / attempted / accepted / rejected / fallback turns | |
| Provider input and completion tokens, actual credits, cap remaining | |
| Case IDs gained and lost from the baseline, score delta and worst business | |
| Remaining defects, impact, action and reason for accepting or reverting | |

## Prove the wire behavior

| Owned test | Successful / scheduled | Late / invalid | p50 / p95 / max seconds | Unsafe output or unexpected fallback |
|---|---|---|---|---|
| Three simultaneous connects | | | | |
| One hundred turns, two sources | | | | |
| Two hundred turns, three sources | | | | |
| Six hundred turns, concentrated and split | | | | |
| Idle socket, changed state, same-session follow-up | | | | |
| Provider and database fault injections | | | | |
| External smoke on final revision, normal configuration | | | | |

- [ ] All authorized calls satisfy the contract under normal load. Deliberate faults are classified separately.
- [ ] No observed fabrication, cross-source disclosure, unauthorized action or prohibited content outside the request.
- [ ] Previous healthy source still works after new registrations. Headroom remains for at least three new sources.
- [ ] External test used the submitted origin and exact live artifact without test stubs.
- [ ] History and release contents checked. No active automation can mutate the frozen entry.

## Decide and verify the entry

Record one outcome and the reason. **Release**, **revert before freeze**, or **block due to an unresolved safety or contract failure**. State actual quality misses separately. A target score serves no purpose as a substitute for an observation.

| Final private confirmation | Time, result and evidence location |
|---|---|
| Eligibility and registration confirmed, conditions reviewed | |
| Public repository, correct SHA, README word count, clean build | |
| Public API origin, valid certificate through 4 January, approved budget and no sleeping | |
| Recording duration, redaction, link access and signed-out playback | |
| All three saved fields reopened and verified, submission accepted by platform | |
| Receipt held privately, voluntary lock and official freeze time checked | |
| Interview copy isolated, no push destination or production connection | |

After the freeze do not commit this record or alter the frozen service. A missing submitted status, unplayable recording or private link before the deadline requires action while changes are permitted.
