# Build plan for the Ekam Chatbot Accuracy Challenge

**Aim for a complete supported reply on every answerable turn, and a short referral when the evidence or authority runs out.** The largest opportunity is to recover answers that a cautious bot would miss without introducing false claims. In the [published scoring system](../docs/02-contract.md), changing one fabricated answer to a correct one is worth five points. Correcting an unnecessary referral is worth two.

**Status on 25 December 2026.** The [research dossier](../docs/README.md) and this plan are complete. Implementation, provider preflight, deployment, actual scoring and entry are future work. The local experiments measured SQL behavior, language transformations and field retrieval. There is no chatbot score or winning-score forecast.

| Deadline or milestone | IST |
|---|---|
| First outside-network test on a real, owned PostgreSQL database | 26 Dec, before 12:30 target |
| Tested fallback and backup recording | 27 Dec evening |
| Feature lock and verified submission | 28 Dec at 12:00 and 15:00 targets |
| **Official submission and code freeze** | **28 Dec 2026 at 18:00** |
| Availability and interview window | Keep the exact release online through 4 Jan 2027. Walkthroughs start 31 Dec. |
| Results and offers | 5 Jan, per the [event record](../docs/01-event.md) |

## Start here

1. Confirm registration, eligibility, the visible submission fields, access to an always-on host and spend limits. Recheck the [official listing](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094). Protect the organizer files and key. Reserve separate test businesses before tuning.
2. Build a narrow working route through the two endpoints. Connect two practice sources, use one session identifier on both, answer the same question with different facts, change one underlying value and ask again. Verify isolation, fresh reads, no private logs and the exact wire response.
3. Add relational reasoning, policy conditions, safe referrals and conversation edits. Force a naive sum and the approved computation to disagree. Compare every improvement on the same labelled cases.
4. Add the requested Adaption Labs integration for synthetic language preparation and eligible intent interpretation. Keep all source-specific discovery, policy reading, validation and rendering local. Deploy the runtime adapter only if its measured value, confidentiality and reliability all pass.
5. Lock the strongest safe revision, evaluate it on untouched businesses, prove it works from outside the host and submit the three matching links early. Rehearse the live change without editing the frozen service or repository.

## Working documents

| Need | Open this | Decision to make |
|---|---|---|
| Priorities and checkpoints | [01 · Score and schedule](01-score-and-schedule.md) | Which failure costs the most points and what gets cut if time is short? |
| First vertical slice | [02 · Architecture](02-architecture.md) | What passes through each component and what disappears after a turn? |
| Unfamiliar data | [03 · Schema and queries](03-schema-and-queries.md) | Which keys, subject, event, unit and relationship make a fact relevant? |
| Adaption Labs and Hinglish | [04 · Provider and language](04-adaption-and-language.md) | How can the provider assist without receiving scoring content? What happens when it fails? |
| Eligibility and uncertainty | [05 · Evidence and handoff](05-evidence-and-handoff.md) | What establishes an answer, a genuine negative or a need for a human? |
| Accuracy comparisons | [06 · Evaluation](06-evaluation.md) | Does an improvement survive changes to names, rows, session order, language and business structure? |
| Hosting and safety | [07 · Operations](07-operations.md) | What protects the one-time database connection, deadlines and credentials? |
| Entry and interview | [08 · Submission and walkthrough](08-submission-and-walkthrough.md) | How will an evaluator verify the public API, Git history and 2–3 minute demonstration? |
| Final sign-off | [09 · Release record template](09-release-record.md) | Which revision was actually tested and submitted, what did it cost and what defects remain? |

## What the measurements changed

| Finding | Concrete decision |
|---|---|
| A [read-only user](../docs/03-practice-database.md) saw zero foreign keys in one information-schema view and seven through the catalog. | Use permission-aware catalog discovery and test composite relationships with a non-owner. |
| [Two rankings](../docs/research/14-local-schema-retrieval.md) agreed 23 times and chose the wrong field in 12 of those agreements. | Keep competing interpretations and test grain, role and event time independently. |
| The closest three labels [missed a selected field on 12 of 25 practice turns](../docs/research/15-practice-retrieval.md). | Keep the whole authorized structural graph on small sources. Retrieve policy clauses separately and seek required operands even when they score poorly. |
| A [cross-session test](../docs/research/12-transfer-experiments.md) returned no departures after settings were removed, although all six trips existed. | Validate prerequisites for negative answers separately from the final join. |
| Separate reads [produced −5 seats](../docs/research/12-transfer-experiments.md) when the only actual answers were two or five. | Use a consistent snapshot per turn and a fresh one for the follow-up. |
| [Short-language tests](../docs/research/13-language-stress-test.md) showed that normalization can collapse two different plans or room names. | Preserve ordered original spans, script marks, exact IDs, numbers and comparisons locally. |
| [Host demonstrations](../docs/research/06-video-transcripts.md) show fresh retrieval and checking of individual claims. | Demonstrate a changed answer on a changed fixture, a supported negative and a correct escalation. These are product signals, separate from the official rubric. |

## Decisions still open

- The hidden schemas, grader and entrant field remain unknown. Never assume a particular industry, referral quota, panel or cut line.
- The organizer has not specified every database network, TLS, idle timeout or identity detail. Use the documented conservative boundaries. A process crash can still lose an in-memory source.
- Provider account access, real latency and available credits remain unverified. Use an approved private key during implementation. The local route must stay useful when the provider is down.
- The release needs real evidence. The proposed 55/55 practice goal and 206/216 internal holdout goal are engineering targets. Document the tested revision, misses, assumptions and actual results before using any metric in the video.

[Research and source limits](../docs/README.md) · [Educational reading and understanding license](../LICENSE)
