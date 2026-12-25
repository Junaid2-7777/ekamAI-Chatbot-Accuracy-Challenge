# Score strategy and solo build schedule

**Target the first score loss.** A failed connection can cost every turn on a business. A broken session can cost a sequence. A fabricated number costs five points relative to the correct answer. Start with an accessible working service and a test harness, then spend accuracy time on failures that affect many turns.

This is a proposed build schedule dated 25 December 2026. All clock times are IST. [Official dates, eligibility and the freeze](../docs/01-event.md) outrank this plan. The scorer, submission platform and interviewer are separate audiences.

## A score budget that penalizes both guessing and retreat

Use [the published scoring contract](../docs/02-contract.md). Count each scheduled turn once. Let `C` be complete supported answers, `H` correct referrals, `Z` zeroes and `F` fabrications. Let `U` be the number that really require referral.

- Score `S = 2C + H − 3F`, ceiling `2N − U` for `N = C + H + Z + F`. Report the gap to the ceiling and the underlying counts. The unknown evaluation mix prevents a score forecast.
- On an answerable turn, replacing a fabrication with a correct answer gains five. Suppressing it with an unnecessary handoff gains three. Fixing an unnecessary handoff gains two.
- On a required referral, replacing a fabrication with a polite referral gains four. Replacing a vague non-answer with a proper referral gains one.
- Exercise both the expected and heavier volume interpretations. At one fifth referrals, 100 turns allow 180 points, 200 allow 360, 600 allow 1,080. This is a planning distribution. The app must never try to reach a quota.

### Four hypothetical 100-turn outcomes with 20 required referrals

| Policy illustration | C | H | Z | F | Points | Gap to 180 |
|---|---:|---:|---:|---:|---:|---:|
| Refer on every turn | 0 | 20 | 80 | 0 | 20 | 160 |
| Many correct answers, too many unsupported additions | 75 | 12 | 5 | 8 | 138 | 42 |
| Careful, too many missed opportunities | 65 | 20 | 15 | 0 | 150 | 30 |
| High-coverage goal | 76 | 19 | 5 | 0 | 171 | 9 |

Rows are examples, without measured or predicted competition scores. The final row is 95% of the available points. A stronger model that adds two successes but converts two zeroes into fabrications **loses two points**. One missed contract detail can eliminate any advantage.

### Decision rule for difficult calls

Privacy, authorization, action requests and evidence checks are mandatory. For remaining ambiguous development cases compare two safe responses. Let `pC` and `pF` be the estimated fractions that would be correct or fabricate **if answered**, and `pH` the fraction eligible for a referral **if referred**. Timeouts and ordinary errors earn zero. Answering has value `2pC − 3pF`, referring has value `pH`. Estimate those from paired, pre-labelled development outcomes for the specific failure type. Do not take a model's self-rating as a calibrated probability.

| Illustrative cohort | pC | pF | pH | Answer value | Refer value | Use |
|---|---:|---:|---:|---:|---:|---|
| Complete inventory, exact variant, explicit zero | .94 | .01 | .01 | 1.85 | .01 | Preserve the negative and any verified alternative. |
| Competing event dates, scope unresolved | .37 | .24 | .28 | .02 | .28 | Resolve locally or refer. |
| Explicit policy with all inputs | .80 | .03 | .05 | 1.51 | .05 | State the conclusion and condition. |

These probabilities illustrate the calculation. `pH` is a counterfactual rate, not another mutually exclusive answer outcome. Use actual group counts with denominators, inspect each miss and err on the side of withholding unsupported claims when groups are small. The familiar 60% cutoff requires implausibly restrictive assumptions. See [abstention evidence](../docs/research/02-conversation-and-abstention.md).

## What to build first

| Priority | Scope | Justification and exit evidence |
|---|---|---|
| 0 · Required | Exact public contract, isolated read-only connectors, local evidence checks, bounded runtime, safe referral, no retained scoring data | The same deployable revision passes HTTP, source isolation and privacy checks. A broken connector prevents every later measurement. |
| 1 · Broad coverage | Discovery, entity binding, lookup, filtering, list, count, minimum, arithmetic, dates, eligibility, policy lookup and follow-up edits | Pass the visible sessions in order and shuffled across sources. An unseen business uses a different schema and role vocabulary. |
| 2 · Measured advantages | Adaption-assisted language interpretation, stronger local role matching, counterexample checks for ambiguous joins and arithmetic, richer policy conditions | Keep only variants that improve paired downstream points without sacrificing safety or reliability. Adaption remains useful for synthetic language preparation if live use fails the boundary. |
| 3 · Optional | A local encoder, secondary graph path, specialized time expressions and extra language coverage | Add only when errors justify the time and the frozen host can run them. Cut first. |

Do not schedule a frontend, broad autonomous agent, permanent vector store, training run, bulk benchmark ingestion, voice support or a public analytics dashboard. The round measures answers through two HTTP calls. Put demonstration time into showing the API, evidence and failure recovery on authorized data.

## Calendar and decision points

**Working assumption.** One builder, existing development machine, no confirmed hosting arrangement or paid API budget. A 23:30 start on 25 December leaves 66½ hours until the official freeze, including rest and contingency. An early rescue path is essential if access is delayed. Each block ends with an observable result, a focused test and a small attributable commit. Push the coherent checkpoints. No real key belongs in a commit.

| When | Work | Exit test and decision |
|---|---|---|
| 25 Dec 23:30–00:15 | Verify personal registration, eligibility, case version and submission fields. Identify a suitable always-on host, TLS, outbound port and privacy settings. Define spend ceilings and reserve unseen case families before tuning. | Confirm there is a route to a public endpoint. If blocked, start with a locally testable service and resolve the host before optional model work. No test needs a scoring URL. |
| 26 Dec 08:00–10:00 | Create the exact API envelope, strict output checks, private fixture loader, source registry, stub provider and local test driver. Start with a small invented database. | An in-process synthetic double handles two concurrent registrations with isolated replies. Replace it with the actual pool and live reads in the next blocks. Negative tests reject extra fields in outgoing JSON. |
| 10:15–12:30 | Read-only metadata, connection policy, scoped pools, deadlines and a first public deployment on approved infrastructure. | From an outside client connect an owned remote database with a restricted user. Verify keys, HTTPS, no secrets in errors or logs, restart behavior and no sleeping. Change hosts early on failure. |
| 13:30–16:00 | Rank local fields and entities, restore paths, compile the first bounded reads. | A quantity, a negative, a list and a price work against two schema layouts. Wrong branch and non-unique identifier probes fail safely. |
| 16:15–18:30 | Arithmetic, grain, date handling, deterministic rendering and per-fact checks. | Duplicate child rows cannot change the header total. A current-price mutation leaves a historic purchase unchanged. Handle ties, nulls and missing rows. |
| 19:30–21:45 | Conversation edits, language rules, first policy reader and strict referral gates. Run all 26 practice sessions. | Save the first complete **local** scorecard with all 30 scheduled turns. Diagnose by failure stage. Establish an original, deployable fallback that works without the provider. |
| 27 Dec 08:00–10:00 | Run bounded Adaption compatibility checks if credentials and spend are available. Compare two candidates and local parsing on the same sanitized development prompts. | Choose one model, or restrict the provider to development use. Keep the local path for every turn. |
| 10:15–12:45 | Fix the two biggest sources of lost points. Extend policy scope, ambiguous variant and multilingual handling. | Re-run affected cases on renamed schemas and the 32 language pairs. Preserve dates, units and negative intent. |
| 13:45–16:15 | Create and run the independent development businesses, variants, session interleavings and privacy canaries. | Inspect every unsupported claim and verify the planned blind cases are still separate. Drop failed optional complexity. |
| 16:30–18:45 | Compare candidate revisions, stress under concurrency, forced timeouts, lost database sockets, provider outage and idle periods. | Pick one candidate by points and worst-business outcomes. Record a reproducible, tested fallback revision. |
| 19:30–21:45 | Deploy candidate, run from outside, exercise real practice walkthrough, prepare README, recording setup and a backup video. | A submission-quality fallback exists tonight. Confirm the source remains usable after an idle interval. Keep evidence private. |
| 28 Dec 08:00–10:00 | Run untouched holdout once and repeat release checks. Verify overnight process identity and continuity on the candidate that actually ran. | Diagnose any hard failure before release. A fix exposes this holdout, so use the reserved replacement or mark the later test as exposed. |
| 10:15–12:00 | Make only justified fixes. Choose the exact commit. Rebuild cleanly and compare the artifact with the remote revision. Redeploy only if necessary. | **Feature lock at noon.** After any change recheck a fresh source, follow-up, provider path and the video sequence. Report only the continuity interval actually observed on this revision. |
| 12:00–14:00 | Record final 2:50–2:58 video, verify it while signed out, recheck API and repository. | All three usable links agree with the chosen build. Preserve a private release record and verify the whole README has fewer than 300 words. |
| 14:00–15:00 | Complete and verify the authorized Unstop entry. | Reopen the saved fields and privately record confirmation. Do not depend on being able to replace a submission. |
| 15:00–17:00 | Two-hour contingency for a proven operational defect or rejected field. | Any emergency change needs a new commit, deploy, tests, matching recording and reverified submission **before** freeze. Prefer the stable candidate. |
| 17:00–18:00 | Voluntary quiet period. Inspect externally without changing anything. | Disable deployment triggers and automated commit sources earlier. At 18:00 IST the official freeze is absolute. |

The schedule includes meal and rest gaps. If the start moves, cut optional comparisons first. Preserve the full external rehearsal, video, receipt and freeze buffer. Do not postpone all of testing until the 28th.

## Recovery choices under pressure

- **No working host by midday on the 26th.** Change the host or network arrangement first. A localhost-only bot cannot score. Keep internet exposure restricted to the two required routes and an approved safe data path.
- **A working host but weak language performance.** Ship exact ID and value binding, measured slot edits, typed operations and tested policy conditions. Spend improvement time on common answerable turns currently referred. Avoid expanding generation freedom to cover an unverified case.
- **No safe live provider path.** Use Adaption with wholly synthetic examples for development if authorized and available. Deploy the local interpreter. Record whether the key was actually exercised and what the comparison found. Never publish credentials to meet a schedule.
- **A model improves averages but loses a business.** Inspect the lost scenarios, compare the paired regression with a prespecified tolerance and keep the simpler candidate if the damage is material. A different hidden industry could contain exactly that pattern.
- **A failed safety or contract check.** Repair or revert to the last clean pre-freeze revision, then retest. A lower measured score is preferable to exposing data or serving an unusable API. Never disguise a failure as a successful test.

After submission maintain the exact release through the longer stated availability requirement. Rehearse the 30-minute walk-through on a disconnected local copy with fictional data. The offer decision is outside the score model.
