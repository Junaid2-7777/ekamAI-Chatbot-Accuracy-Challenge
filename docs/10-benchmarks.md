# Benchmark report

**26 December 2026** · [Release code](https://github.com/Junaid2-7777/ekamAI-Chatbot-Accuracy-Challenge/tree/b9fd2bc80ac859e383052d5512aef8d57725dd9d) · [Aggregate JSON](benchmarks.json) · [Run the tests](09-running.md) · [Build log](../plan/10-build-log.md)

The release earned **277 of 277 available points** on three known suites. Those results measure regression coverage. To see how the system handled an unfamiliar business before any fixes, start with the [first attempts](#unseen-schemas). All results here come from project tests. The organizer’s hidden databases and rankings were unavailable.

## What counts as a pass

A supported answer earns two points. A correct human handoff earns one. A miss or unnecessary referral earns zero. A fabricated claim costs three. A session passes only if every scored turn passes. See the [challenge contract](02-contract.md) and [scorer](../evaluation/scoring.py).

We score the practice pack once, even though we replay it in different orders. For language contrasts, only the final question of each scored branch counts. Repeated loads, hosted retries, provider comparisons and unseen-schema trials contribute **zero** turns to the following total.

### Known fixtures

| Business | Factual passes | Required handoffs made | Sessions passed | Points |
|:--|--:|--:|--:|--:|
| [Practice retailer](03-practice-database.md) | 25/25 | 5/5 | 26/26 | 55/55 |
| Bus timetable | 14/14 | — | 14/14 | 28/28 |
| Mobile plans | 15/15 | 1/1 | 16/16 | 31/31 |
| Studio hire | 16/16 | — | 16/16 | 32/32 |
| Theatre tickets | 8/8 | 7/7 | 15/15 | 23/23 |
| Equipment rental | 12/12 | 3/3 | 12/12 | 27/27 |
| Classes | 12/12 | 3/3 | 14/14 | 27/27 |
| Parcel tracking | 12/12 | 3/3 | 13/13 | 27/27 |
| Library | 12/12 | 3/3 | 13/13 | 27/27 |
| **Total** | **126/126** | **25/25** | **139/139** | **277/277** |

No unnecessary handoffs, penalized answers or HTTP errors were observed on these 151 scored turns. The checks look for required facts, forbidden claims and correct handoff flags. A pattern check can miss an incorrect extra detail. Inspect the actual replies when evaluating a new business.

**Practice.** The original ZIP loaded 7,626 rows across eight tables. Two shuffled schedules each reached 55/55 on the private answer checks. The public [replay command](../evaluation/replay.py) separately produced identical replies across one and six workers, with no missing checks. That command checks structure, flags, selected numbers and repeatability. Full semantic review also needs the organizer’s key and rows. The repository excludes the archive, private answer checks and transcripts.

**Language.** The [contrast set](../evaluation/language.py) reached 114/114. Both sides passed for 29/29 fully specified pairs. For example, “refund possible hai ji?” asks about eligibility, while “refund kar dijiye” asks for an action. Of the 124 language messages, 60 established context, 61 were scored and three deliberately ambiguous questions were left unscored.

**Four businesses.** The [development set](../evaluation/development.py) reached 108/108. These schemas distinguish daily rental from a refundable deposit, active holds from expired ones, dispatch from delivery, and available copies from a library’s total holdings.

### Why the example works

The [class register](../evaluation/development.py) gives Clay Basics ten seats. At the fixture’s reference time, four are confirmed, two have valid holds, holds on three seats have expired and one booking was cancelled. Only six seats count against capacity. When the customer asks whether five people can fit, the service resolves the same class, reads the records again and answers **no**. Asking it to book a seat instead requires a human.

[Practice mutations](../tests/test_practice_mutations.py) change prices, ties, payment thresholds, stock, holidays, order scope and dates. All five tests passed. [Three additional tests](../tests/test_rate_cards.py) change quantity bands and location fees, and check that an individual membership cannot supply a public plan’s location.

## Hosted API

The public origin is `https://ekam-support.vercel.app`. Send JSON to `POST /connect` and `POST /chat`. Opening the bare origin in a browser returns 404 by design. The [operator guide](09-running.md#serving-a-source) shows the payloads, credentials and limits.

Three owned PostgreSQL sources registered concurrently in **5.124, 5.130 and 5.130 seconds**. The slowest of 378 chat checks took **7.350 seconds**. The challenge allows 60 seconds to register and 30 seconds per chat. These are client measurements from one rehearsal.

| Scenario | Passed | What was checked |
|:--|--:|:--|
| Initial conversations | 15/15 | Each source answered a follow-up and declined the same context-free question in a new session |
| Three complete business suites | 45/45 | Classes, parcels and rentals earned 81/81 points across 39/39 sessions |
| Reused session IDs | 144/144 | The same 24 IDs were used on each of three sources for two turns |
| Switching subjects | 168/168 | Each of 42 conversations changed its subject and repeated the follow-up |
| Delayed follow-ups | 6/6 | Two groups of three resumed about 331 and 344 seconds after setup |
| **Total** | **378/378** | **Repeated checks on synthetic data** |

A separate set of **12/12** route checks verified method handling, JSON validation, duplicate fields, media type, size limits, unknown handles and private cache headers. Three earlier conversations also resumed after a deployment change, roughly 37 minutes after setup. The test database was retired after verification. No test credentials are needed to register a new authorized source.

## Local load

The [load harness](../evaluation/load.py) interleaves synthetic conversations and keeps each session in order. The four simultaneous local registrations completed in 144.3–291.0 ms. Chat measurements include the local HTTP call and database work. The 95th percentile uses the nearest-rank method.

| Chat checks | Workers | Sources | Sessions passed | Points | Median | p95 | Maximum |
|--:|--:|--:|--:|--:|--:|--:|--:|
| 100 | 1 | 2 | 60/60 | 180/180 | 4.1 ms | 5.7 ms | 36.2 ms |
| 200 | 6 | 3 | 120/120 | 360/360 | 14.3 ms | 24.7 ms | 185.5 ms |
| 600 | 12 | 3 | 360/360 | 1,080/1,080 | 27.6 ms | 53.2 ms | 71.0 ms |
| 200 | 12 | 1 | 120/120 | 360/360 | 33.8 ms | 40.0 ms | 45.2 ms |

All **1,100 checks** passed across **660 sessions**, including 880 factual responses and 220 expected handoffs. They earned 1,980/1,980 points with zero wire errors. They repeat known cases to exercise concurrency. They do not add 1,100 distinct questions.

## Unseen schemas

The project reserved four groups of synthetic businesses before reviewing the answers. Each group contains three new databases, 84 sessions, 120 turns, 24 expected referrals and a ceiling of 216 points. The code and fixture manifest were pinned before each first run. Review used the underlying rows, the question and the proposed answer, including any extra claims. The [evaluation protocol](../plan/06-evaluation.md) describes the stricter grading rule.

| Group | First revision | First points | First sessions | Revision after review | Replay points | Replay sessions |
|:--|:--|--:|--:|:--|--:|--:|
| H0 | `92b4ec7` | 29/216 | 24/84 | `a56453f` | 187/216 | 72/84 |
| H1 | `6fe4d92` | 31/216 | 25/84 | `a56453f` | 156/216 | 60/84 |
| R0 | `1857950` | 114/216 | 46/84 | `a56453f` | 198/216 | 78/84 |
| R1 | `f552353` | 41/216 | 34/84 | `b9fd2bc` | 154/216 | 65/84 |

These groups reveal how much unfamiliar conventions can hurt. Each first attempt used a different version. Once a group had been examined, it became development material. The four replay records in the [JSON record](benchmarks.json) include separate per-business points, factual successes, referrals, misses and penalties. All eight runs completed without HTTP errors.

**What changed on R1.** The first run handed off all 24 required cases. It also attached individual customers’ zones to public plans five times. Those unsupported claims cost three points each. Counting them as misses would give 56 points instead of 41. The release excludes individual membership links from public location discovery. It also checks quantities, rate boundaries and fee units against current rows. The replay had 65 supported answers, 24 correct handoffs, 31 misses and zero penalties. The 31 misses include 29 unnecessary handoffs. There is no additional blind result for this release.

## Extended tests

The following experiments measure different properties. Their counts can overlap. The [development record](../plan/10-build-log.md) preserves earlier checkpoints and calibration decisions.

| Check | Revision | Result | Interpretation |
|:--|:--|:--|:--|
| [Local interpreter](../evaluation/adaption.py) | `b9fd2bc` | 42/42 points, 24/24 sessions | 18 supported answers and six appropriate referrals without a provider call |
| Established business coverage | `a56453f` | 1,200 HTTP turns, 48 databases, 192/192 required referrals | 927 of 1,008 answerable prompts received answers. Coverage alone cannot establish correctness |
| Paraphrased conversations | `6ecb9ee` | 6,000 HTTP turns, 4,080 sessions, 48 databases, zero wire errors | 4,403 rewrites. All 762 designated referrals stayed referrals. 2,206 of 3,340 comparable factual replies matched exactly |
| Schema changes | `2f4e263` | 800/800 unchanged after reordering and 800/800 after quoting | Same questions across 32 databases. Other changes removed foreign keys or renamed fields |
| Expanded schema changes | `f552353` | 3,600 HTTP turns, 48 databases | 1,193/1,200 identical replies after shuffling rows and columns, and 1,193/1,200 with quoted names |
| Original dialogue comparison | `b9fd2bc` | 1,560/1,560 unchanged | Fast in-memory diagnostic against the previous baseline, excluding R1. No PostgreSQL or HTTP scoring |

The six coverage groups each had eight fictional businesses, 168 answerable turns and 32 required handoffs. The attempted answer counts were 145, 146, 149, 160, 163 and 164. All six groups had zero wire errors. In the separate paraphrase run the local median was 33.5 ms, p95 was 75.3 ms and maximum was 651.7 ms. Identical replies can still be wrong, and a rewrite can change the customer’s meaning.

Adaption Labs helped generate and vary fictional questions. The [release packager](../evaluation/package.py) excludes the optional adapter. Production does not send queries, database content or chat messages to a language model.

## Reproduce the public checks

Use the [setup guide](09-running.md) for dependencies, PostgreSQL permissions and the organizer ZIP. Run these commands as an ordinary user from the repository root. For the exact application snapshot, check out `b9fd2bc` in a separate clone.

```sh
uv sync --frozen
uv run python -m evaluation.run development --seed 1207 --workers 6 --show all
uv run python -m evaluation.run language --seed 1207 --workers 6 --show all
uv run python -m evaluation.load
uv run python -m evaluation.adaption
uv run pytest -q
```

With the verified practice archive, also run `uv run python -m evaluation.replay` and `uv run pytest -q -m practice`. Without it, practice tests skip. Synthetic reserve sets, private grading material and disposable hosted sources are excluded. Their recorded aggregates are available for inspection. Latencies vary with the machine and network.

### Release checks

- **All 596 tests passed in one run** on the released implementation with the practice ZIP present. The run took 12 minutes 48 seconds. It includes the rate, membership and practice mutation tests.
- The full suite before the transport changes passed 591/591 on `a56453f`. On `f552353`, 588 tests passed and five hit database or worker setup timeouts. An isolated rerun covering those cases passed 15/15.
- A clean anonymous clone of `b9fd2bc` passed all 319 tests that need no PostgreSQL server. A separate 28-test selection passed, including the three new rate and membership cases. Ruff passed lint and formatting across 206 files.
- The [narrated demo](https://drive.google.com/file/d/1mDheq2gsJT47CtZTU4yRMtBEKbHJq0S8/view?usp=drivesdk) records `f552353`. The release returned identical answers and handoff flags for all eight local practice messages and both public synthetic messages. The video uses a synthetic voice, captions and masked credentials.
- Each of the 101 deployed files matched the release package. Verify the manifest with `uv run python -m evaluation.package --revision HEAD`. Its SHA-256 digest is `350f3785223df6f3fd70d10ec60e38a97484882584580a2145c794ac2dfe5b08`.

[Return to README](../README.md) · [Implementation history](../plan/10-build-log.md) · [Usage terms](../LICENSE)
