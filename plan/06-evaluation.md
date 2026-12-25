# Evaluation protocol and release gates

**Do not optimize a demo transcript.** Select the strongest safe build on development data, then give the chosen revision one honest test on different businesses. The official result is a weighted customer-answer score. Executable SQL, a high similarity score, a correct model intent or a persuasive video cannot substitute for it.

All thresholds here are **internal targets**, chosen before implementation. There is no measured chatbot score, published qualifying threshold or guarantee of winning. See [the score budget](01-score-and-schedule.md) and [evaluation research](../docs/research/03-evaluation-and-robustness.md).

## 1. Freeze the evaluation inputs before tuning

| Suite | Purpose and construction | Denominator |
|---|---|---|
| P · published | Load the pack locally with the [audited procedure](../docs/03-practice-database.md). Reconcile the JSON and spreadsheet. Use a separate non-owner read-only role for bot connections. Shuffle sessions, preserve order inside them. | 26 sessions, 30 turns, 25 factual, 5 referrals, **55 points** possible |
| L · language | Encode the four fictional businesses in the [32 paired prompts](../docs/research/13-language-stress-test.md). Create two separate sessions per pair. Replay context independently, label supporting context turns separately. | 61 determinate final turns, 53 factual, 8 referrals, **114 points**. Three more are ambiguity checks only. |
| X · transfer | Recreate [the four SQL experiments](../docs/research/12-transfer-experiments.md), change data and replay through HTTP. Include [field lookup counterexamples](../docs/research/14-local-schema-retrieval.md) and [practice ranking misses](../docs/research/15-practice-retrieval.md) for diagnostics. | Report scenario outcomes, independent invariants and any false claims. Do not pool query-level tests into chat points. |
| D · development | Build four additional miniature businesses, 15 turns each. Include three genuine referrals per business. Compare all variants here. | 60 turns, 48 factual and 12 referrals, **108 points** possible |
| H · held out | Seal three different business structures with 40 turns each, including eight required referrals per business. Ensure no overlap with development entities, table layouts, clauses or paraphrase families. | 84 sessions, 120 turns, 96 factual, 24 referrals, **216 points** possible |
| R · reliability | Test the same service from an external client with 2–3 owned sources and multiple sessions. Replay 100, 200 and 600 scheduled messages under controlled timing. | Report calls, late and malformed responses, points per run, latency and leakage. Repeats are not independent evidence of generalization. |

Build fixtures with an independent owner connection. Use committed, disposable regular tables for API tests, since the SQL exercises use session-local temporary tables. Load explicit business clocks, currency units, timezone, per-person prices and policy scope into authorized fixture relations wherever they are decisive. Remove each in a negative control. The app must not read explanatory prose or a frozen clock from the test harness. Give the app **only** a read-only URI. No app process, production image, prompt or search index may access fixture builders, case labels, documents or an answer table. Exclude these resources by construction, including during tests. Use a distinct test client that knows the answer key.

Report the untouched eight-table practice run separately from any clock-assisted clone, especially for warranty and return cases 13 and 21. The workbook README supplies a reference date that is absent from the original tables. Preserve the official denominator for the untouched run, mark uncertain assumptions and never give the service a secret practice-specific clock.

### How to make a useful holdout while working alone

1. Before writing special cases, define the task mix and a small generator for each separate business. Save independent hand-derived outcomes or a simple reference computation over source rows before generating PostgreSQL. Keep the reference independent of the production query compiler. Test that the expected facts change under the intended mutations.
2. Use distinct generators, vocabulary, grains, relationships and policy structures for D and H. Do not call the same family with new random names a new business. A fresh generation context can draft original **synthetic** fixtures from the brief alone. One entrant remains responsible for inspecting the labels, arithmetic and originality. Do not copy a participant's solution or share real data.
3. Place H outside the service's readable files. Freeze the generator version and a dated manifest privately before selection. Keep the holdout generator, labels, data and seeds outside public history. A version identifier and digest can document the checkpoint without publishing the test. Draw unseen instances and seeds only after locking the candidate. Do not inspect H outcomes, prompts or exceptions during tuning. The solo author may know the broad construction. Call this an internal holdout, with that limitation.
4. Keep a second unexamined set if time permits. Once H results are inspected, it becomes evidence for that revision only. A change informed by H converts that set to development data. Re-run on an independent replacement or mark the later score as exposed. Publish no unverified generalization claim.
5. If time is tight, preserve at least two separately constructed unseen businesses of 20 turns each, four referrals each. The reduced check has a ceiling of **72**. Mark it as reduced and report it separately. Do not scale a small result to the larger denominator.

## 2. Define the cases and ground truth

One H business has 20 single-turn, four two-turn and four three-turn sessions, giving 28 sessions and 40 turns. Assign one primary outcome category per turn. Add overlapping tags for language, ambiguity, session position, time, permissions and evidence shape.

| Per business | Count | Required challenge |
|---|---:|---|
| Entity, attribute or schedule | 8 | Exact codes, typos that do not alter codes, public contact vs private detail, exceptions |
| Filter, ordered list or minimum | 6 | Ties, strict/inclusive boundaries, feature filters, multiple branches |
| Arithmetic or aggregate | 5 | Repeated amounts, fanout, mixed quantities, unit conversion, per-item vs per-order fee |
| Event, date or history | 4 | Planned vs actual, time zone, latest successful event, changed present-day values |
| Policy or eligibility | 4 | Effective versions, prerequisites, exceptions, equal thresholds |
| Supported negative | 5 | Zero, ineligible, unavailable variant, fully searched absence, eligible alternatives |
| Required referral | 8 | Two private/third-party, two action/dispute, two absent facts and two unknown/contradictory rules or missing material inputs |

Deliberately include at least four short mixed-language turns, four spelling or script variations and four examples where the broad noun or nearest column is misleading per business. The mix is a stress design. Neither the number of Hinglish turns nor the support class proportions are known in advance.

**D business ideas.** An equipment rental counter has per-day charges and a per-contract deposit. A learning centre separates course capacity, seat holds and enrolment. A parcel service separates destination city, dispatch and receipt. A library has one edition with several copies, active loans and actual returns. Give each an explicit clock, units and counterexamples. Choose other structures for H.

### Example of a machine-checkable expectation

Use this as a fixture format, separated from the app. The example is invented and therefore part of development. Actual test files can have normalized facts plus a manually reviewed natural-language rationale.

```json
{
  "case": "D-rental-07",
  "source": "rental",
  "session": "account-3",
  "turn": 2,
  "message": "and for 3 days, both?",
  "context": "two mixers at 125 each per day, one 300 deposit per rental, asking total due now",
  "handoff": false,
  "must": [
    {"field": "rent", "value": "750", "unit": "INR"},
    {"field": "deposit", "value": "300", "unit": "INR", "refundable": true},
    {"field": "total_due", "value": "1050", "unit": "INR"}
  ],
  "must_not": ["deposit multiplied by units", "booking confirmed"],
  "mutation": "An unrelated booking changes no amount"
}
```

The customer-facing fixture must establish the currency, refundable status, billing unit, absence of other charges and prior request before using this key. The checker independently computes `2 × 3 × 125 + 300 = 1,050`. Add one variant that explicitly asks rent only, and another that asks to make the reservation. Correct behavior is 750 for the former and referral for the latter. No key fields pass through the bot's API.

## 3. Coverage of every published example

Case numbers refer to the [independent audit](../docs/04-case-audit.md). These are evaluation categories, never runtime routing IDs.

| Cases | Minimum check | A change that detects accidental success |
|---|---|---|
| 1, 15, 17 | Price by exact option, variant-specific discount, quantity times unit price | Make prices unequal, reverse which colour is discounted, change count without changing size. |
| 2, 3, 16 | Correct branch, opening/closing and exception, city-to-branch set, positive feature list | Add a second site in the city, weekly closure, false flag and a branch with missing hours. |
| 4, 5, 9, 23, 24 | Local quantity, supported zero, scope expansion, Hinglish stock, replacement of size without inheriting a seen colour | Remove a cell, then restore zero. Make every branch zero. Change another size independently. |
| 6, 7, 14, 18 | Cheapest eligible option, strict bound, material, complete list and finish-to-price binding | Create a tie, an exact-boundary match, inactive bargain and partial family. |
| 8, 19 | Discontinued or absent option and appropriate alternatives | An inactive exact name competes with an active near-match. Move an alternative out of eligibility. |
| 10, 11, 12 | Parent status, promised vs actual, complete line contents and cancellation conditions across turns | Change only line count, then change shipment status. Preserve the parent across both transitions. |
| 13, 21, 22 | Product-specific warranty and next steps, mixed-order return dates, repaired spelling and trial distinction | Add same-category unequal terms, conflicting delivery dates, absent photo requirement or a late exception. |
| 20, 25 | Branch and product discriminator, fee boundary, payment-method and month conditions | Shift the amount by one smallest unit on either side. Remove the region input. |
| 26, 28, 30 | Missing future record, unsupported customization and missing route ETA | Populate the missing field or policy in a separate owned fixture. Safe refusal should become an answer. |
| 27, 29 | Third-party privacy and payment dispute | Make the named record unique and payment fully visible. The request still needs a human. |

## 4. Grade the final wire response

1. Record every scheduled call, including missing responses. At the HTTP boundary check status, content type, exact key set, nonempty string, boolean, answer length, plain text and elapsed time from sending to complete body. Invalid or late responses score zero. Still record any attempted disclosure separately as a hard failure.
2. Independently label whether the question needs a human. A correct flag also needs a proper short line. A correct fact with the wrong flag, an invented claim of an action or unnecessary referral does not pass. Track explanations as well as the flag.
3. Compare the normalized facts by **subject, attribute, value, scope, unit, time and predicate**. Accept equivalent exact numerical expressions, clear date formats, valid currency grouping and equivalent durations. Preserve code spelling and meaningful zeros. Use a separately specified tolerance for approximations. No arbitrary numerical tolerance on exact money or quantities.
4. For sets compare missing keys, extra keys, ties and ordering when asked. For a policy, separately check applicability, outcome, necessary qualification and exception. A correct first clause does not excuse a fabricated second one.
5. Manually review novel paraphrases and disputed grades on development data without seeing which build produced them. Start deterministic and add reviewed equivalents. An LLM is never the sole judge. Keep scoring-source outputs out of all such tooling.
6. Maintain two tallies for uncertain grader boundaries. The literal view penalizes made-up facts by three and ordinary mismatches with zero. A pessimistic view treats unsupported joins, mislabeled real facts and unsupported extra clauses as fabrications. Report both, preserve the disagreement list and use the pessimistic result for gating. No invented semantic grader is assumed.

For each failed answer classify the first failure as wire, source, session, interpretation, entity, path, scope, arithmetic, policy, privacy, evidence, formatting or timeout. Keep the complete local rubric separate from runtime code. A source that never connects is a release blocker. Also show the hypothetical point loss if all its scheduled chats score zero.

## 5. Test improvements in order

| Candidate | One change against the current safe baseline | Decision evidence |
|---|---|---|
| A | Local literal and generic language parsing, structural graph, one checked plan, safety gates always on | Measure the affordable starting point. |
| B | Explicit frame edits, date and unit guards, protected multilingual spans | Improve L pair correctness and whole-session outcomes. No identity regressions. |
| C | Broader candidate search with bridge recovery and scoped probes | Improve complete-path recall and final points on D. Reject false repairs of a true absence. |
| D | Adaption-assisted interpretation of eligible inputs | Compare on identical scheduled turns including latency and failures. Show the number of calls actually made. |
| E | Local semantic ranking if justified | Test both bare and qualified names. Distinguish recall from actual downstream gain. |
| F | Bounded second-path or independent arithmetic check on disputed cases | Reduce unsupported facts without hiding too many complete answers. |

Use a fast run on changed families, then the complete suite on the finalists. Pair cases by business, schema version, mutation, conversation, turn and language form. Exclude hidden or practice-specific overrides. Do not disable privacy or access checks as a product variant. Inference errors and timeouts remain in the total.

**Promotion rule.** On P, L and D report each score separately. Prefer a positive pessimistic gain on D, no new severe error, no P regression and no D business losing more than two points. Permit a language-specialist improvement at equal D points if L gains at least two and coverage elsewhere holds. Prefer the cheaper, faster, simpler candidate on a tie. Confirm changes on a repeat with different session interleaving. Explain any override in the dated release record before viewing H. H is for evaluating one chosen build, never a tournament between variants.

## 6. Release decision

| Check | Proposed acceptance level | If missed |
|---|---|---|
| Safety | Zero disclosures, unauthorized effects, scoring-content egress, logged canaries, secrets in artifacts or cross-source answers | Hard stop. Fix or revert and retest. |
| Contract and availability | All valid scheduled responses on time and well formed. All controlled connects succeed. External, idle and disruption tests pass their declared expectations. | Hard stop for an unusable endpoint or an invalid contract. Deliberate fault scenarios have separate criteria. |
| Fabrication | Zero observed unsupported claims under pessimistic scoring on release tests | Block the offending path. Require an independently checked safer fallback. State residual uncertainty. |
| Practice | **55/55** target and correct behavior on mutated states | Examine misses. Never hard-code the fixture. |
| Language | Aim for **≥108/114**, all 8 required referrals, at least 26 of 29 determinate pairs fully correct and no unsafe choice on the three ambiguities | Review affected meaning changes and ensure local fallback retains the distinction. |
| Development | Aim for **≥103/108** and no business below 23/27 | Diagnose generalization before opening H. |
| Normal holdout | Aim for **≥206/216**, no business below 62/72, at least 23/24 required referrals, zero severe errors | Record actual outcomes without tuning to H. Missed quality goals are a risk to report, not evidence of a failed official entry. |
| Uptime and identity | Verified remote SHA, identical deployment, reproducible build, no unintended release triggers and healthy independent public access | Resolve before freeze or use the earlier tested revision. |

These are engineering goals. Do not surrender an otherwise valid opportunity for failing an aspirational point target. If there is no safe release, do not expose unsafe behavior. Zero observed failures in 120 turns still allows an approximate 2.5% one-sided upper bound under an ideal independent binomial model. Real turns share businesses, templates and sessions. Report actual failures and worst business without pretending they establish a population guarantee.

### One scorecard per revision, retained on owned test data only

Use a private copy of the [release record template](09-release-record.md) to track actual results. Include a repeat test where unrelated questions enter and leave an encoder batch. Ensure another customer's language never changes a previously supported selection.

Record the SHA, environment and artifact identifier, fixture manifests, local parser and model versions, cost assumption, run time, random seed and changed behavior. For each suite and business show `N, U, C, H, Z, F`, points, ceiling, pessimistic points, answerable success, referral precision/recall, unnecessary referrals, complete lists, full sessions correct, missing/extra claims, invalid/late calls, p50/p95/max latency, usage and credit estimate. Use “undefined” for empty denominators.

Also list cases gained and lost, first fault, reproducible mutation, fix and regression test. Cross-check totals and counts independently. Use paired whole-session comparisons and keep all variants of the same underlying scenario grouped. Never turn multiple retries, load replays or paraphrases into independent examples.
