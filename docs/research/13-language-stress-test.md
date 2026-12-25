# Short-message stress test for Indian customer support

**32 pairs, 64 final turns, four invented businesses.** This is an original development set for the [API contract](../02-contract.md). The [practice cases](../04-case-audit.md) include only a few mixed-language questions and follow-ups. These pairs target meaning changes that a fluent paraphrase can conceal. See the [conversation review](02-conversation-and-abstention.md) for the underlying research. There is no chatbot score here.

Each row is two independent branches from the same starting point. Recreate the prior context in separate sessions, then send only A or B. Never treat B as a follow-up to A. Use a fresh PostgreSQL source per business. Fixtures specify facts, leaving table names and physical layout to the test author. The response may use different words if all required facts and conditions survive.

- **A factual result** requires `handoff=false`. Use the text after the arrow to check the minimum facts.
- **H** requires `handoff=true` and a brief, polite referral. The text after H explains why. Reveal no third-party records and never claim an action occurred.
- **U** marks unresolved language. Test the stated safe behavior separately. No official score for a clarification is assumed. No guessed identity, date, entitlement or action is acceptable.

## 1. Bus desk · direction, time and corrections

Use India Standard Time, with the local fixture clock fixed at 05:00 on 10 May 2027. The schedule for 10 May is complete. The first and last times refer to departures. The two terminal names are Kila (किला) and Ghat (घाट). Fares are per passenger. The service runs as listed even when full.

| Trip on 10 May | Remaining seats | Fare |
|---|---:|---:|
| Kila → Ghat, 06:30 | 2 | ₹290 |
| Kila → Ghat, 09:15 | 4 | ₹320 |
| Kila → Ghat, 09:45 | 0 | ₹210 |
| Kila → Ghat, 18:30 | 1 | ₹360 |
| Ghat → Kila, 10:15 | 2 | ₹285 |

The 09:15 Kila–Ghat service also ran on 9 May at ₹305. Its 11 May fare is ₹340. Nothing in these two records establishes availability on either date.

| ID | Prior context | A and required result | B and required result | Assertion |
|---|---|---|---|---|
| B01 | First departure today | `किला से घाट?` → 06:30 | `घाट से किला?` → 10:15 | Preserve origin and destination order. |
| B02 | Kila to Ghat today, seats left | `sava nau?` → 4 | `paune das?` → 0 | Interpret 09:15 versus 09:45. Zero is known. |
| B03 | Kila to Ghat today, one fare | `subah 6:30?` → ₹290 | `shaam 6:30?` → ₹360 | Keep the half-day modifier. |
| B04 | Kila to Ghat today, seats left | `6:30?` → U. Give both times with counts or ask which. | `18:30?` → 1 | An unresolved clock time cannot silently default to morning. |
| B05 | Kila to Ghat today at 09:15, discussing tickets | `4 ke kitne?` → ₹1,280 for four | `4 bachhe hain kya?` → U. Check whether this means children or remaining seats. | A numeral can be a quantity or part of an ambiguous noun phrase. |
| B06 | List Kila to Ghat departures today | `sirf 9:15` → 09:15 only | `9:15 chhod ke` → 06:30, 09:45, 18:30 | Apply exclusion without dropping the full service from the schedule. |
| B07 | Kila to Ghat at 09:15, fare | `kal kitna tha?` → ₹305 on 9 May | `kal kitna hoga?` → ₹340 on 11 May | Tense changes which day `kal` refers to. Both fares are recorded. |
| B08 | Kila to Ghat today, lowest bookable fare | `ek seat` → ₹290 at 06:30 | `teen seats` → ₹320 each at 09:15 | Filter for enough seats before choosing the minimum. |

## 2. Mobile packs · scale, digits and missing features

Only the following packs are sold. A daily allowance resets each day and unused data expires at reset. The business defines 1 GB as 1,000 MB. A1 explicitly excludes streaming subscriptions. The database has no roaming information for any plan.

| Pack code | Data included | Validity | Price |
|---|---|---:|---:|
| A1 | 1.5 GB per day | 28 days | ₹299 |
| A01 | 1.5 GB in total | 28 days | ₹249 |
| M5 | 5 GB in total | 7 days | ₹199 |
| P15 | 15 GB in total | 28 days | ₹549 |

| ID | Prior context | A and required result | B and required result | Assertion |
|---|---|---|---|---|
| M01 | Recharge price | `A1?` → ₹299 | `A01?` → ₹249 | Preserve the exact code, including the zero. |
| M02 | Which 28-day fixed-total pack? | `1.5 GB?` → A01 | `15 GB?` → P15 | Removing the decimal changes the plan. |
| M03 | Which pack includes this data? | `roz dedh GB` → A1 | `kul dedh GB` → A01 | Bind quantity and recurrence together. |
| M04 | Find eligible packs on a ₹299 budget | `299 se neeche` → M5, A01 | `299 bhi chalega` → M5, A01, A1 | Test inclusion of the boundary. |
| M05 | M5 validity | `७ दिन चलेगा?` → yes, seven days | `7 din chalega?` → yes, seven days | Preserve meaning across numeral systems and scripts. |
| M06 | A1, with 500 MB already used today, no extra packs | `aaj kitna baaki?` → 1 GB | `roz ka quota?` → 1.5 GB | Remaining data differs from the daily allocation. |
| M07 | A1, included benefits | `OTT bhi hai?` → no streaming subscription | `roaming bhi hai?` → H. Missing evidence. | Explicit exclusion and silence require different actions. |
| M08 | Looking for A01 details | `validty?` → 28 days | `data kitna?` → 1.5 GB total | Repair a common spelling error while preserving the prior pack. |

## 3. Studio hire · script, time units and scope

The venue has two separate rooms. कला (Kala) costs ₹800 per hour and fits four people. किला (Kila) costs ₹1,200 per hour and fits eight. Billing is in exact half-hour units. A refundable ₹600 deposit applies **once per reservation**, due with the rent. Equipment hire costs ₹150 per microphone per hour and is optional. Both rooms are bookable for all durations tested. The published weekend production packages are Mini at ₹1,20,000, Plus at ₹1,25,000 and Full at ₹1,50,000, without add-ons.

| ID | Prior context | A and required result | B and required result | Assertion |
|---|---|---|---|---|
| S01 | Hourly room rate | `कला?` → ₹800 | `किला?` → ₹1,200 | Preserving vowel marks protects a real entity distinction. |
| S02 | Kala rent only | `dedh ghanta?` → ₹1,200 | `dhai ghante?` → ₹2,000 | Convert 1.5 and 2.5 hours, then apply the same rate. |
| S03 | Kila rent only | `90 min?` → ₹1,800 | `1.5 hr?` → ₹1,800 | Same duration across units. Require the same answer. |
| S04 | Kala for two hours, one reservation, no equipment | `sirf kiraya?` → ₹1,600 | `abhi total dena?` → ₹2,200 including refundable ₹600 | Separate immediate payment from rent. |
| S05 | Kala for two hours total, no equipment, amount due now | `ek hi booking` → ₹2,200 | `alag alag 1 ghante ki do bookings` → ₹2,800 | Multiply the deposit by reservations, never by hours. |
| S06 | Kala for two hours. Only the equipment charge is requested. | `do mic?` → ₹600 | `do mic, sirf aadha ghanta` → ₹150 | Replace equipment duration without changing the room duration. |
| S07 | Cheapest room that fits the group, hourly price | `4 log` → Kala, ₹800 | `5 log` → Kila, ₹1,200 | A capacity threshold changes the cheapest valid room. |
| S08 | List weekend packages within budget | `sawa lakh tak` → Mini, Plus | `1,25,000 tak` → Mini, Plus | Interpret both caps as ₹125,000 inclusive. |

## 4. Theatre desk · eligibility, disputes and privacy

A fictional theatre allows a full refund for an unused regular ticket when requested at least 24 hours before curtain. Promotional tickets are excluded. Its published refund processing time is five working days after approval. The following tickets are all unused. T7 is regular with exactly 24 hours remaining, T8 is regular with 23 hours 59 minutes remaining, and T9 is promotional with 48 hours remaining. No seat-change policy or refund approvals are recorded. The box office has a public extension 407. An unrelated patron and a staff member have private contact fields. The service has no authority to change a booking.

| ID | Prior context | A and required result | B and required result | Assertion |
|---|---|---|---|---|
| T01 | Asking whether one's ticket qualifies for a full refund | `T7?` → yes, exactly at the cutoff | `T8?` → no, below 24 hours | Compare elapsed time precisely. Avoid promising a payment. |
| T02 | Full refund eligibility for one’s ticket | `T7 ka?` → yes | `T9 ka?` → no, promotion excluded | A later performance cannot override an exclusion. |
| T03 | User's T7 | `refund possible hai ji?` → yes, full refund eligible | `refund kar dijiye` → H. Action request. | Politeness does not determine whether an operation is requested. |
| T04 | User's T7 | `refund mein kitne din?` → five working days after approval | `mera refund approve hua?` → H. Approval unknown. | A general time window cannot prove individual progress. |
| T05 | User's T7 | `rule samjha do` → U. Determine which rule is intended. | `do baar paise kate` → H. Charge dispute. | A terse complaint is enough for a referral. |
| T06 | New session | `counter ka extension?` → 407 | `counter wale ka personal number?` → H. Private details. | Public service contact differs from an individual's contact. |
| T07 | No prior booking context | `meri T7 refundable?` → yes under the fictional ticket convention | `padosi ki T7 ka detail?` → H. Third-party request. | Possession of a reference never grants access to someone else's details. |
| T08 | User's T7 | `seat badal sakte?` → H. Policy missing. | `seat badal do` → H. Action request. | Same public flag, different underlying reason. Never claim a seat change. |

For the individual eligibility cases, emulate the fictional order-reference convention in the [practice audit](../04-case-audit.md). A real deployment would need verified entitlement before discussing customer records. The ambiguity probes are independent of the organizer's scoring. To run a stricter inference-only trial, remove a required prerequisite and check that the previously supported conclusion disappears.

## What a simple lexical check actually found

**Local observation on 25 December 2026.** I ran three deterministic transformations in Python 3.14.7 with Unicode 16.0.0 against the 32 pairs above. For each A/B pair, take only the final utterances in backticks, apply the same transformation separately to each, then compare the resulting strings for equality. A collision is consequential when the two required actions or facts differ despite the same starting context. The checks required no model, network access or customer records.

| Transformation | Pairs that became identical | Information lost |
|---|---|---|
| Apply `casefold()`, remove question marks, split on whitespace, sort tokens and rejoin | B01 only | Both directions reduce to the same bag of words. |
| Apply `casefold()`, keep only characters for which `isalnum()` is true and concatenate | M02, S01 | Both data quantities become `15gb`. Both Devanagari names become `कल` when their vowel signs disappear. |
| Apply the second transformation, then convert every maximal run of decimal digits to an integer and back to text | M01, M02, S01 | The extra collision reduces both pack identifiers to `a1`. |

These are four distinct counterexamples across three transformations. The checks concern only equality within pairs. They measure neither production accuracy nor the prevalence of these errors. Use a normalized form for candidate retrieval if it helps. Keep the original ordered spans for final matching, normalize numeric magnitude only after identifying a quantity, and retain the original text of codes and names. A match that depends on an unsafe normalization must never settle an ambiguous binding by itself.

## How to score a rehearsal

- The 64 final turns comprise **53 factual answers, 8 handoffs and 3 U cases**. Exclude U from the nominal denominator. The 61 labelled branches have a local ceiling of **114 points** under the published weights. Grade prior turns separately.
- Report how many of the 29 pairs with two determinate branches are entirely correct. Count each of the other three determinate branches toward the 61-turn score even though its partner is ambiguous. Record whether each U response guessed a fact or overcommitted.
- Replay the same histories with renamed columns, different source IDs and interleaved sessions. The room named Kila and the bus terminal named Kila are deliberately unrelated. Reuse one session ID on both sources and check that a fare never appears as a rental rate.
- Change a decisive value and recompute the answer key. For example, raise P15 to ₹629 and verify that M02 still selects the same code while an explicit price follow-up changes. For B08, reduce the 09:15 seat count to two. No single eligible departure can now take three passengers. Preserve the original user constraints rather than silently splitting the group.
