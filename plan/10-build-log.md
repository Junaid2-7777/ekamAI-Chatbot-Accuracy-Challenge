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

## Adaption experiment

- The key passed live hosted-model discovery and smoke requests. Four fresh-generation batches produced 24 fictional pairs. All kept their identifier and numeric literals. Manual review caught mislabeled bounds and procedure questions posing as actions. Use vocabulary and reviewed contrasts only. Do not score an unreviewed generation or replay it as a lookup table.
- Measured 24 paired, original end-to-end turns with the no-network path and two optional marker classifiers. Both variants produced **zero changed wire replies**. All scored 12/42 with the initial parser (15 factual passes, 3 misses, 6 responses to cases requiring referral, charged pessimistically). The misses include capacity vs availability, historical stock, eligibility and action ambiguity. These are now development cases.
- For Gemma 4 31B IT, 24 requests yielded 2 accepted proposals, 21 rejected and 1 timeout. End-to-end p95 was 5.022 s versus 0.013 s locally. For Gemma 4 26B A4B IT, there was one rejected output, three HTTP 429s, then the circuit breaker skipped 20. Its p95 includes skips. The two trials reported 4,180 + 1,283 and 181 + 50 input + output tokens respectively, about 0.00084 credits combined at the documented uncached rates, excluding the timeout, generation, other experiments and unreported usage. This is an estimate, not a bill.
- Leave the public entry point **local only**. A synthetic trial is available via `uv run python -m evaluation.adaption --live`. Invalid hints, marker loss, auth failures, timeout and throttling fall back to local execution. Transport tests require identical outbound content for the same message across different databases, preceding answers, changed values and read failures. After local guard improvements fewer messages may be eligible. No key or external API is needed in a release build.

## Hosting decision and boundaries

- The paired 24-turn development set now passes locally with 18 answers and 6 referrals after correcting capacity, inventory tense and action gates. This is an exposed regression suite.
- An authenticated personal Vercel Hobby project is available. Use FastAPI in a single region, without Git auto-deploys. The connected project is separate from the CLI workspace. A permanent single-process host was unavailable. Use an explicit positive list from Git for every deployment, excluding the model adapter, test material and local files.
- Change from [the operations proposal](07-operations.md). Keep the local worker's short random handles for a conventional server. In a serverless deployment a cold worker cannot rely on those handles alone. Return a randomized, authenticated encrypted capability over only the validated connection parameters using a separate server-only key. The original URL is never returned. The token is opaque and can be longer than the short example in B2. Treat it as a secret. A receiving worker rechecks network restrictions and discovers the schema again if necessary. Never write URLs, passwords, schemas or query results to a cache.
- Store only minimal encrypted caller constraints in [regional ephemeral cache](https://vercel.com/docs/runtime-cache) under an opaque session key, never in a CDN or log. Keep a warm-worker fallback. Use separate authenticated contexts for sources and sessions. Cap lifetime at midnight IST after 4 January 2027. Cold workers can lose follow-up context on cache eviction. A source can still handle a full standalone turn. The worker's socket and admission caps are per instance, not fleet-wide. These limitations warrant live rehearsals across inactivity and different workers.
- Three independent restricted roles in a disposable [Neon test project](https://neon.com/docs/reference/claimable-neon) see separate, original synthetic businesses. This replaces uploading the restricted organizer workbook for remote tests. Local-to-hosted PostgreSQL passed verified TLS, channel binding, role isolation, live catalog discovery and three representative questions. Local practice replays continue against the complete organizer pack.

## First public rehearsal and local load

- The 27-file FastAPI bundle from cc88ccf matched the deployed file digests at the [HTTPS origin](https://ekam-support.vercel.app). Three external POSTs to /connect completed simultaneously in under 4 s with distinct handles. Confirmed real answers and follow-ups for each synthetic database. A standalone deposit fragment resulted in a full list rather than a reference-specific answer. Require an explicit subject on that fragment.
- Reduced transaction setup from three round trips to one static read-only control batch. A normal gap in the evidence now rolls back without destroying a healthy socket. Test request cancellation separately.
- The local R replay passed 100/200/600 turns and 200 more concentrated on one source. The 600-turn run with 12 concurrent sessions had p50/p95/max 54/108/155 ms and scored 1080/1080. These repeated original fixtures test wire quality, timing and isolation. They give no evidence about unfamiliar questions. The first checker treated a capitalized location as case-sensitive in normalized output. Corrected that comparison before the matrix.

## Scope and attribute checks

- [The field study](../docs/research/14-local-schema-retrieval.md) now has a typed structural regression test for 32 roles under both column orders. This is a hand-authored alias test, not an unseen retrieval benchmark. Compile roles once per in-memory catalog. Re-evaluate all values on every turn.
- Added 51 assertions against five more combinations of unfamiliar terms, holiday calendars, location-specific price rows, boolean exclusions and historical receipts. The initial build passed 12 of these difficult cases. The revised build passes all 51. Follow-up tests caught a destination response repeated for weight and an eligibility answer based on the wrong location. Maintain the user-supplied date expression and resolve it again from the current clock.
- Before opening the internal holdout, exercise additional independently generated **open development** businesses. The purpose is to find new errors in language, units and scope. Their generated labels require review. These cases are separate from the two sealed groups.

## Wider development coverage

- Confirmed three idle HTTPS sessions survived 20 minutes without another registration. Replayed a follow-up with the original handles and constraints after deploying 79e7915. All three were still correct. Verified 30 deployment files against committed Git objects. An overnight idle check is separate.
- Eight additional original businesses in open development have 200 prompts, with 168 marked factual and 32 marked for referral by the generator. Before changes the system attempted 50 of those 168 facts. **Attempts are not correct answers**. Review exposed wrong units, another person's records marked answerable, unprovable facts, incorrect arithmetic in the draft key, empty results treated as unknowns, and some unsupported replies. Maintain the privacy boundary in [the evidence plan](05-evidence-and-handoff.md) even when the draft expects disclosure.
- Separate mixed key/value settings from generic public text. Suppress unrecognized setting values in PostgreSQL. Use the business's current effective terms, preserve applicable exceptions, and separate absolute dates from relative eligibility thresholds. A stated cutoff does not establish the time remaining without the right clock.
- Distinguish a booking, an invoice, a payment attempt, a settled payment, a refund request and line totals. Scope child reads to the exact caller references. A calculation on up to three explicitly named non-contact amounts saves only those caller inputs and operations. Re-evaluate every operand inside a fresh read-only snapshot. Never add ledger payments and their invoices together. Skip ambiguous grains and mixed-currency sums.
- An original receipt had an explicit line total that disagreed with the quantity times the unit rate. Preserve that total and mention the discrepancy. The database supplies no basis for explaining its cause. A practice mutation also caught a Windows encoding error in the multiplication sign. Keep all source and generation paths UTF-8.

## Location, currency, quantity and grain

- Resolve public location details separately from the offerings sold there. Apply amenity conditions to the same location as the opening day. Distinguish closed, inactive, missing and open with no stated hours.
- Test changing tariff dates, date boundaries, per-unit scaling, option choices and bundles. Re-read current offers and recompute the user's original ordering for references such as “that cheapest one”. In a price mutation the other product correctly becomes cheapest. Do not persist the identity of the past winner.
- A public batch had both bookings taken and seats left. Its remaining seats were being returned as seats taken. Read the column with the requested meaning at the correct grain, check its bounds and count each scheduled cohort once. Separate minimum group sizes from party counts and cost ceilings. Check unit prices for each passenger category before summing a party quote.
- Use negative controls for unresolved qualifiers, including an unknown city and an unsupported special edition. Distinguish a device's operational status from its current availability and from the power rating of its linked class. Never use an unavailable device to quote a bookable rate.

## Scheduled performances

- A filtered count for one room was being taken from a seat group under a different showing. Separate work, event, room, venue and seat group using the structural links. Keep the user-supplied date and time apart from the entity labels. For a request about the previous screening use the original screen and local day. Do not carry the selected movie over to the adjacent show.
- The original follow-up could inherit a seat group without any completed identification of its show. An orphaned “that show” now needs a human. A null or inconsistent remaining count cannot establish sellable seats. Rehearse with changed counts and a cancelled event whose children still show open seats.
- The first set of eight extra open businesses has reached 142 attempted factual answers in 168 generator-designated factual turns. All 32 originally designated referral turns returned a referral. Some private third-party requests are among the 26 remaining. Further experiments will use a new mix of original businesses with informal mobile messages, typed codes, service conditions and multi-attribute questions. Neither set replaces the reserved groups.

## Exposed assessment, 200 additional turns

- Collected 145 supported factual answers and all 32 originally requested referrals in an exposed replay after fixing daily rates, misplaced start-time intent in cancellation questions and public location codes. This is **322 of 368** under the original labels, charging the other 23 turns zero. These are provisional human judgments on the development material, with errors in the synthetic key, not a blind result. No sample strings are used to route requests.
- The additional 23 referrals break down by business as 8, 7, 4 and 4. The review includes third-party names and account-level history, protected payment instruments, a missing clock and follow-ups lacking a lawful identified subject. Keep the original denominator above. A post-hoc correction cannot establish unseen accuracy.
- A second open series has eight more independently generated businesses and 200 turns. The first run under 809140e attempted just 46 factual answers of 168, **some incorrect**, and referred all 32 designated cases. Several failures arise from answering the wrong measure or using the cheapest child row of a different kind. Fix common structures and add altered fixtures. These tests are separate from both reserved groups.
- In privately generated fixtures only, a string “null” in a non-text field means SQL NULL. Normalize it at insert time. Two of the new businesses needed this to load. Preserve the exact generated manifests and never treat an ordinary text value of “null” as missing.

## Testing independent subjects in the same database

- Preserve a catalog parent when batches, kits or optional extras are linked to it. Choose the requested subject first. The fee for a class can differ from its kit price and from the amount paid by one attendee. Compare only like measures. Verify branches with identical names by locality, including changed opening dates.
- A booking code containing “book” and a numeric suffix was incorrectly blocked as a command. Preserve tightly delimited identifiers apart from action grammar. Conversely, an instruction to shift a booking received its current status and a challenge to a fee received the policy. Add explicit procedure versus action tests and reject disputes before querying the database.
- Distinguish ticket counts from assigned seat numbers, item counts from billed amounts, and kit costs from the main booking fee. Show both stored and line-derived item counts on disagreement. A generated comparison omitted an entire fee line. Keep an auditable calculation reading both child sets even when the draft key says otherwise.
- Read conditions and exclusions from separately stored public rule columns. Preserve percentages and periods. Check each endpoint and intervening range when a wording such as “more than 36 hours” might cross a second refund band. Withhold a single numerical answer if multiple bands can apply. A public policy reply is never a promise to refund.
- In the independent library tests, a branch can hold the only copy of a book even while it is out on loan. Keep its location and state together. A copy marked both damaged and available requires a person to check. One overly broad book route intercepted a branch Wi-Fi question. The four original development businesses passed again after the correction.

## Cross-worker replay

- The deployment at cc517fb matched all 43 packaged source files. The original three idle sessions resumed through a replacement deployment after 5,223 seconds. A separate public replay at nine overlapping requests lost one follow-up out of 45 turns. Three repeats passed all 135. A more targeted run of 72 sessions at six concurrent callers passed all first turns and 69 of 72 immediate second turns. All three misses were referrals, with no cross-source answers. Only newly invented fixtures in owned staging were used for the public probes.
- The async runtime cache client may return after a failed write. Check for the exact signed ciphertext on readback, retry once under a bounded deadline and recheck a cold miss. A signed reset must replace the old conversation as well. The added tests simulate a silent failure and slow propagation. These probes cannot establish the cause of every observed miss or guarantee consistency under eviction. Continue the public replays and the longer idle session test.

### Conversation changes during immediate replay

- On 18db557 the uploaded sources matched Git, but the same two-turn probe still got 69/72 follow-ups, with a new 60-session run at 59/60. A four-turn test switched between two subjects with distinct answers in each session. Ordered immediate turns scored 30/30, 28/30, 30/30 then **20/30**. The ten fourth-turn errors used the first subject instead of the second. There was no spill between sources, but this is a material same-session failure. Waiting 1.6 seconds after the two subject changes gave all 120 correct. A shorter 320 ms pause in a two-turn test still lost six follow-ups.
- Give signed frames a monotonically increasing version within a session and never replace local state with an older version. Allow a 1.7 s propagation interval inside the response deadline only on an effective change or explicit privacy reset. No external pacing assumption. The per-region cache remains ephemeral and the measured interval cannot guarantee consistency. Repeat the stale-subject exercise and record latency before release.

## Inventory, price and catalog eligibility

- A brand, model, option and store can each have separate identifiers. Bind the city and requested colour or size before summing, show the component quantities, and keep model pricing distinct from location stock. An empty entry for a specific product in a sparse ledger does not establish zero. A fully linked catalog can support a narrower negative such as no listed products at a given store. A disabled brand and an online-only model are different facts.
- Reapply only the customer's requested attributes, limit and ordering on subsequent turns. A yes/no property check tests the selected item without replacing it with a different one that has that property. A combined request such as “wireless and waterproof” needs evidence for both. A stored discount and a base price may be on the same row. Only a specifically optional discounted price has a regular-price fallback.
- In the two additional open retail fixtures 39 of 42 designated factual prompts now have answers. The three gaps involve a payment instrument and a missing inventory entry with a dependent sum. All eight designated human cases were referred. Language scored 114/114, development 108/108. The growing combined test suite exceeded the original shared worker's registration limit. Start an isolated service for each test module, without raising the production capacity or changing the explicit saturation tests.

- **2ec4961 public verification**. All 43 uploaded files matched. New connects took 2.701, 2.702 and 2.875 seconds. At six concurrent callers, 42 sessions × four turns with a subject change passed 168/168 with zero artificial client pauses (maximum 6.567 s). The 45-turn rehearsal at nine overlapping calls passed 81/81 points (maximum 7.773 s). A second, independent 72-session × two-turn probe passed 144/144 (maximum 4.044 s). The most common response time on changing sessions was about 2.7 seconds. This is experimental evidence on one origin with three synthetic databases.

## Package quotes and rental records

- Price extra options only when their requirements match the requested package. Re-evaluate the caller's named choices or ranked selection on each turn. A comparison with a particular bill says whether the **amount** matches today's quote. That alone cannot prove the customer bought those components. Check namesakes, NULL eligibility, a changed add-on price and a changed ordering. The open service business reached 19/21 generator-designated factual replies and all four handoffs. The two gaps ask for staff names.
- In rentals, report the actual charge lines for that booking, distinguish waived fees, and keep a listed rate separate from an effective rate per quoted day. Marking an asset as rentable does not establish availability on a particular date. Expose an inspection's non-release mark alongside the separate ledger entries if a partial release was recorded. The second open rental business now has 21/21 factual replies and 4/4 handoffs. A standalone answer to a disputed refund remains out of scope. The added cases check missing inspection rows, impossible over-release, NULL waivers, actual times and unrecognized extra fees.

## Subscription events and normalized transport

- Use public plan fields for installation, monthly fees, speed and usage limits. Treat an unknown allowance separately from an explicit unlimited-data flag. A subscription is evidence about that subscriber, never evidence for public plan coverage. Resolve dated bills per reference. Query an outage on its actual start in business time before applying the stated duration test. “Exceeding” excludes the exact threshold. Meeting the duration criterion does not establish that a credit was issued.
- Separate routes and directional prices from individual runs and assigned vehicles. A missing actual time cannot be filled with the planned one. For ordered vehicle questions, repeat the previous user's seat and feature filters on fresh data. Reject an unknown amenity, including air conditioning inferred from a manufacturer or marketing label. Use a valid declared UTC offset if the source has no IANA time zone.
- On the open subscription set 15/21 generator-designated factual turns returned facts. Missing coverage, a NULL cap, two dependent turns and an undocumented restoration procedure explain the other six. On the normalized transport set 19/21 returned facts. The other two ask about a third party's payment and an attribute not stored for one of the vehicles. All eight designated human cases in these two businesses were referred. One generated key incorrectly denied that any vehicle has charging and lacks water. The supporting row was present.
- Select the next candidate only after retesting P, L, D, the full integration suite and both eight-business open sets. The added structures are being considered at the original ceiling on P/L/D for large paired improvements on separate development businesses. The reserved groups have not informed these changes.

## Record code length and line arithmetic

The 209 tests and P, L and D all passed on d52f82c. Replaying the two extra development sets still caught three consecutive lost turns in one session. For a long reference the code comparison handler took precedence over the line items in “X and Y on Z”. Recognize an explicit scoping phrase first, require that Z identifies a header and match every requested line within that header. Preserve comparison across separate references. Test this with short and long codes, a mismatched unit price and missing or unrelated lines. Continue to treat staff names, personal records and absent facts in generated tests as possible annotation errors, and charge a zero against the original fact labels when we decline them.

Use the [setup guide](../ops/getting-started.md) and [locked dependency inventory](../ops/dependencies.md) with the current revision. The positive deployment manifest and a standalone uv environment replace the originally considered container. No extra image registry, Docker daemon or hosted model is required.

## First blind test • 26 December IST

- Locked pushed revision 92b4ec7, artifact e29cc157df5ebe342e5e1a575e215fdf14c28224a1946cc94524d22769bf9f30, after 209 tests, 55/55 twice on P, 114/114 on L and 108/108 on D. The first extra set returned to its reviewed 145 factual replies and 32/32 designated handoffs. The second had 147 attempts and 32/32 handoffs. One of those 147 omitted a general condition attached to a policy. When a generator labels a private or ambiguous request as factual we still charge a miss for declining it. Extra cases do not change the P/L/D denominators.
- Ran the first three reserved businesses in PostgreSQL through the HTTP checker with seed 117 and five clients before reading the scenarios, example keys or replies. Private results SHA-256 2016211fee08fdccd0cdb2cb27abcb63063f82b12d2aedc9bb62a5cdc8c19dde. All three connections and 120 replies met the protocol. Chat p50/p95/max was 18.8/73.2/149.9 ms locally.
- Inspected the actual tables and all replies. Insist on compound answers, material exceptions, application of a requested threshold and the original handoff flags. The literal result was **32/216**. The stricter result was **29/216**, far below target. Across 84 sessions only 24 passed in full. A few generated labels themselves conflict with rows or request another person's details. Neither those issues nor the 81 declined turns labelled answerable change the denominator.

| Business | C | H | Z | F, strict | Strict score |
|---|---:|---:|---:|---:|---:|
| Vehicle service | 3 | 6 | 30 | 1 | 9/72 |
| Food pickup | 1 | 7 | 32 | 0 | 9/72 |
| Lodging | 3 | 8 | 28 | 1 | 11/72 |

One feature search resolved the wrong location and a pending arrival date was misdescribed as an actual event. The first counts as a wrong answer on the literal tally. A generic rule in response to a demand, an unrelated question or a required handoff earns zero even when quoted accurately. Extensive misses involve longer mixed-language clauses, several questions in one message, composite public attributes, receipt details and natural identifiers containing dates. The earlier development ceiling poorly predicted transfer.

**Plan revision.** Retain these first results permanently. Treat this group as development from now on. Tighten subject resets and event semantics first. Extend common comparison, label resolution, language, numeric, policy and parent/child logic and test on different vocabulary, units, changed facts, missing evidence and opposite qualifiers. A separate third batch of eight open businesses with 200 turns started with just 46/168 factual replies attempted and all 32 required handoffs. Its generated education fixture required a type-only repair, swapping two columns of values that put booleans into a date field and dates into a boolean field. Preserve the original privately. No organizer data was used in generation. Keep the second three-business reserve sealed until the next independent test.

## Subject, time and branch corrections

- Limit the phone-number exemption to a structured letter, date and serial reference in a transaction question. A separate phone number still blocks. Clear the previous private reference on an ownership challenge or a failed lookup of a new reference. Check both the user-facing reply and a subsequent context-only question. Read booked dates independently of actual check-in or check-out fields. An unknown actual arrival stays unknown.
- A generic word in one location's longer name was winning an unqualified facility search. Remove generic place fragments, require the named attribute at each candidate and test mixed positive, negative and NULL values. A daily vehicle limit can support a comparison, never a confirmed open slot. Pair a business-wide maximum with its documented per-location scope.
- Apply the source's enabled values, clock and currency to public terms. Check opening and closing times on a single business setting only when no branch is implied. Test changing clocks, days, rates, availability, location features and missing evidence. The subject and event group passed 100 focused tests. The location and settings fixtures passed 87 HTTP checks and both previously unsupported claims were corrected on replay.

## Numerical predicates and re-evaluation

- Bind a comparator to a dimension such as minutes, months of coverage, service interval or money before using it to choose a product. Handle both bounds of an interval, inclusive comparisons, zero-month warranties, exclusions and ties. Unknown values never count as zero. For a follow-up, repeat the filters against the current snapshot using user constraints only. A new named subject drops the filter.
- An action detector rejected product names ending in “change service”. Keep direct change requests blocked while allowing factual duration questions. Match applicable warranty terms without attaching another offering's special warranty. In a development case the generator missed one in-range service. Retain both from the database.
- A 46-test run covering quantities, language, practice, field semantics, scope, pricing and re-evaluation passed. The new live PostgreSQL fixture checks 26 requests, including a change that replaces both tied winners.

## Public offer conditions

- A numeric order reference can coincide with a spending threshold. Resolve explicit quoted currency amounts separately. Calculate a tier discount only when the public terms give a simple percentage, ordered amount, exact currency and no unresolved cap or exception. Give a conditional price, never imply a customer's balance or membership has been verified. Retain common exclusions beside named coverage and pair a forfeiture rule with its corresponding cancellation window.
- Checked 77 requests against disposable PostgreSQL instances, then reran 18 focused tests through HTTP including practice and changed or disabled terms. Mixed scopes, a missing tier offer and an inactive offer have distinct tests.

## Scoped work, advances and refund evidence

- Use exact caller references on the bound source. Include quantity, historical planned or actual cost and independent payments when requested. An ambiguous per-line cost times a quantity greater than one needs reconciliation before reporting an extended service total. Distinguish a service with zero charge from work whose actual cost is unknown.
- Separate refundability, a recorded refund amount, the refund posting date and the usual processing rule. Only an actual refund timestamp supports an actual date. A payment timestamp cannot substitute. Do not infer that funds reached a bank. A missing amount differs from a recorded zero. Protect requests for payment instruments, action requests and named third-party histories before lookup.
- 96 focused tests passed including practice and the paired language fixtures. Includes 26 new live HTTP cases with a database edit, a ledger of split payments, pending work, a refund whose local date rolls over at midnight and isolated follow-ups.

## Price increments, baskets and historical receipts

- A catalog with explicitly additive option prices can have purchasable items with no children, one marked default each or disabled options. Keep product and option eligibility separate. Resolve pack labels (including digits and weights) before counting ordered packs. Apply dietary flags and both numeric endpoints before ranking and preserve tied prices. An unlabeled allergy or ingredient question does not follow from a vegetarian flag.
- Historical order details use the purchased unit prices and line amounts. When the header subtotal differs, name both amounts. Do not repair one to agree with the other. Display pickup commitments and recorded pickup independently. Never include customer instructions or change a status.
- 45 tests passed including 46 new requests on a changing menu, mixed baskets, disabled variants, scoped receipts, practice mutations and transfer. Independently regraded both practice shuffles at 55/55. In the open pickup fixture the generator missed an eligible price and selected the wrong vegetarian minimum. Follow the rows, preserve the original drafts privately and grade the answers by inspection.

## Linked accommodation and amenities

- Keep the property's reported room count, listed types, room availability, room capacity, active status and the operational status of its amenities independent. Filter across multiple features before comparing capacity or rate. Explicitly describe the inactive parent of an operational amenity. An available room type cannot confirm a particular booking date.
- Compute room nights and weekend uplifts separately. Extra bedding above the stated capacity is conditional. Only a scoped applicable rule can supply its fee. A recorded charge equal to some multiple of a public service rate is insufficient evidence that this particular service was booked. Reject an unsupported breakdown. Cross-check reserved nights against the check-in and check-out dates. Preserve an actual event independently.
- 82 direct requests including a missing policy topic passed, followed by 31 focused HTTP and unit tests. Lock the first exposed-group replay here before further evaluation. Its result measures development progress. It cannot replace the original blind result.

## Review of the first exposed group and another synthetic set

- At 1267b47, 260 tests passed. Both shuffled practice runs scored 55/55 across 26 sessions. L scored 114/114 and 29/29 complete pairs. D scored 108/108. The first exposed group replay scored 183/216 (80 correct answers, 23 appropriate referrals, 17 misses and no fabrications under manual review). 70/84 sessions passed. The three business scores were 63, 54 and 66 out of 72 apiece. Generation errors and questions requiring private information stay in the denominator. This is a development replay after seeing all three schemas. Keep the first blind measurement.
- A separate 200-turn development group covers eight additional businesses including shops with different pack sizes, classes, events and stores with outlet prices. At 1267b47 the strict review found 33 correct, 32 referrals, 132 misses and **3 unsupported price answers**, scoring 89/368. Include every turn, even when a draft expectation is wrong. A generated boolean and date column misalignment was repaired before loading one fixture. The original draft and the row corrections remain in private evaluation material.
- Extend the unseen checks by two more three-business groups generated with Adaption. Files are pinned under manifest digest `732c266f36bbb7bc6da2141d3e66371a722b44af22105768ba807423c3113a39`. The newly generated businesses, including topics, stay unopened until testing a committed version. These are additional synthetic checks separate from the original reserve.

## Service catalogs and outlet prices

- Bind a catalog service independently from any location-specific offer. No local price follows from a missing or null rate, and a service can be inactive even if no price rows exist for it. State which unit and price source are being used. Resolve named base prices without accidentally attaching outlet names. Require an exact set of distinct component codes when quoting a package. Re-evaluate the customer's location, service and spending limit for each follow-up.
- The new 29-request PostgreSQL fixture passes through HTTP, including missing and changed rates, ineligible locations and bundles, loose word spacing and a dangling component code. 51 focused tests passed. The two unsupported site price claims are corrected in the exposed set. Reject extra matches before summing multiple named offers. A conditional question about a missed event can use its public terms without inferring the status of a refund.

## Hypothetical questions after a transaction

- A field-only question about a payment instrument stays private. An ordinary follow-up about an already supplied reference can still be answered. An ownership change, third-party request or a failed lookup for a new reference clears the previous transaction. A conditional warranty or pickup question without a personal reference can instead select the public rule. Give the deadline and its stated consequence without adding a promise.
- Corrected the private diagnostic tracer to clear the same state as the HTTP service. Use actual wire replies for all scoring. 40 focused tests passed including blocked subjects, denied fields, fallback to a general rule, practice and mutations.

## Basket thresholds and settings

- Use exactly one eligible shipping tier at the quoted spend. Check both endpoints, distinguish a waived charge from a missing row, and reject conflicting and scoped tiers. A threshold in the business settings can answer a question about the threshold. It cannot fill a gap in the tiers. Compare an explicit hypothetical spend to a public loyalty threshold without asserting rewards or account status. Keep the stated return and exchange windows separate.
- Resolve matching currency codes and full names for the same currency. Require a single currency and decline unsupported conversions. 24 focused tests passed including 24 new PostgreSQL requests on exact endpoints, edited settings, conflicting bands and gaps.

## Pack sizes, energy ratings and mixed baskets

- Disambiguate pack weight, capacity, quantity, unit price and the literal plus signs in a grade. Keep flavor and product family separate for a change of variant. An inventory table with item identifiers, product types, actual prices and no stock count can be a catalog. Join it to the stock rows at a branch and to product-specific warranty conditions. A missing quantity at one showroom does not establish a stockout.
- When asked to combine items, require one eligible selection per named line. Resolve quantities, validate one currency, reread the selections and recompute the subtotal and any tax on every turn. Store only customer constraints. A quote never adds anything to an account or places an order. Do not autocorrect a comparator to a product name. In development, “least” was one edit away from a catalog noun and changed the intended set.
- 68 in-process requests and 50 focused tests passed, including changing a price between the subtotal and the tax, changing an energy rating, and rechecking the language, transfer and practice fixtures. The extra pack size that caused the third unsupported quote is now excluded.

## Store inventory and public headcounts

- Preserve the difference between the sum of posted location rows and the independently stated catalog total. When they disagree report both. A complete location-specific listing can support “no limited edition items are listed” even if catalog stock elsewhere is positive. A missing specific cell cannot justify an out-of-stock answer. Use explicit care, color, material and limited-edition fields instead of trying to infer them from a title.
- Public headcounts may be read only from an aggregate column on the location. Staff names, shifts and contact information stay private. Re-bind the caller's earlier cities before combining locations. Repeat a stated property filter when the caller switches cities. A location without a requested feature can support a negative.
- 144 direct requests passed, followed by 66 focused tests including privacy, site filters, mixed levels of inventory, changed counts, language, practice and transfer.

## Post-purchase services

- Treat a ticket scheduled for an order as a separate event. Keep its completion time and ticket status distinct from its scheduled time and order status. With two tickets, an unresolved “it” cannot identify either one. Only a verified complete link supports absence.
- Match a caller's product words within the exact purchased lines, including an item that is no longer listed. Re-resolve those words and their line number on a refund follow-up. An approved amount says nothing about settlement. Do not surface private case reasons. Reject a dangling line and a mixed-subject request.
- 58 tests passed. Both added PostgreSQL fixtures were rerun with a reference switch and an additional self-reference form, 34 requests in total. The local tracing helper now treats any unexpected exception as a test failure even for an anticipated handoff.

## Preserve reference tokens

- An identifier can begin with the record type itself. Consuming that type as a label could query an unrelated numeric suffix. Keep the complete contiguous user token, case, slashes, underscores, hyphens and leading zeros intact. An explicit label separated by whitespace, a colon or a number sign remains distinct. Never fall back to a shorter reference.
- Added an actual collision with five records alongside 14 spelling controls. A slash-separated spelling caught a discrepancy between the two tokenizers. After correcting it, 61 focused tests passed including practice, source transfer, receipts, language and development.

## Volume prices, historical charges and time of delivery

- Compute an exact quantity at the inclusive bulk threshold with one matching material, size and color. Keep price limits separate from line quantities. Re-evaluate a previously ranked option at the requested rate. A bound that straddles two prices cannot support one unit price.
- Use the charged amount for a historical job even after a price change. Label the comparison to the listed base price and state a what-if quote separately. Identify the unique latest proof by version and check approval directly. Ignore notes. Recognizing a first-person introduction does not establish authentication or relax the non-contact reference convention. A paper type cannot authorize card information.
- Compare two delivery timestamps as instants, retaining their offsets. A delivery a few minutes late on the next local day need not be a day late. A delivery on the promised day can be hours late. Preserve calendar-day comparisons for date-only promises.
- 81 direct requests passed and 60 tests passed in the focused run, including two other businesses with delivery and service records, practice, transfer and the language set.

## Regression checkpoint at 45ed9e2

- 291 tests passed. P scored 55/55 on both schedules, L 114/114 with 29 complete pairs and D 108/108. On the first exposed group the reviewed result was 187/216, including 82 correct answers, 23 correct referrals and 15 misses. All 72 passing sessions out of 84 were complete. The 200-turn development group that started at 89/368 improved to 231/368. All three unsupported prices were corrected. One request to guarantee a future completion date got back the job charge. Treat this as a miss.
- Comparing every wire reply found six lost facts on a grocery source. An incidental pack-weight column was selecting a handler that could not apply the product's location. Keep the owner relationship and its pricing, diet and availability information together. The focused replay restored those six. The job that has no guaranteed date now gets a referral. Remove special requests, referral codes and previous transfer codes from the transaction projection. 110 direct checks and 48 focused tests passed.

## Change the approach to unfamiliar catalogs

- Ran 45ed9e2 from Git in an isolated directory on another eight Adaption-generated fictional businesses (200 turns). This is a development set with a recorded first run. **21 complete factual answers, 30 correct referrals, 142 misses, 3 unsupported assertions and 4 additional unsafe substitutions.** Strict score 51/368 and literal 63/368. Do not infer transfer from scores after seeing individual businesses. All remaining sealed groups stay separate.
- An incidental column could silently choose a handler. A price override was acting as a mandatory product, suppressing unmatched cheaper options. Some full names and aliases were ignored. An ordered size or format could be discarded in favor of a different variant. A failed turn could turn an unresolved pronoun into a new search over all stores. A matching FAQ category could stand in for an entirely different answer.
- Give precedence to a complete relational interpretation. In particular bind the requested product and variant, then the offering and site, then eligible rates and stock. Extract comparable dimensions before choosing a quantity. Treat optional site rates as overrides, never as the whole set. Require the requested measure, explicit scope and supporting facts before giving a reply. Use small changed fixtures and replays across other sources to check each change. Preserve the preference for a referral when a fact would require guessing.

## Payment schedules

- Use a validated order link and one consecutively numbered payment schedule. Check expected, received, state and currency on each instalment. Sum partial amounts exactly once and reconcile the planned sum against the recorded payable amount. Decline a missing or duplicate instalment, inconsistent state, cancelled order or a competing payment ledger. Keep due and actual dates separate.
- An earlier illustrative answer subtracted a partially paid amount twice in the balance. The stored payments of 13,200 and 4,000 against 33,000 leave 15,800. Follow the stored facts, including on a changed payment between requests. Resolve ordinals in the question before treating alphanumeric text as another reference.
- 52 focused tests passed, then 35 including checks for cancelled orders after consolidating the monetary field lookup and updating status aliases.

## Offered classes, sites and seats

- Filter the course's actual teaching language, mode, remaining seats and price independently from the branch offering it. Use direct availability only when it agrees with the capacity and occupied count. An enforced over-capacity rule is separate from the number of seats. A past opening date is distinct from the first date of a class.
- All 25 turns on the exposed education business were correct after review. 32 tests passed after adding a second, identically named batch with a different mode between a filtered recommendation and a start-date question. The follow-up must retain the user's original mode even when a shorter title is repeated.

## Branch prices and scheduled sessions

- Join a sellable edition or SKU to inventory at an active site, then apply a valid local price if one exists. Keep base and marked prices separate and honor missing, overlapping and future rates. A missing stock row cannot prove zero. Resolve title, format, size words and numbers in a name before parsing purchase quantity. Reapply branch, ranking, budget and the user's requested count to fresh rows on follow-ups.
- Separate confirmed sessions from product listings and generic rules. Use a source clock to choose an upcoming start, and keep capacity distinct from remaining seats. An active store without published hours cannot prove it is open right now. Deny private payment instruments and retain an established purchase only for field-only refusals.
- 15 focused PostgreSQL tests passed including the two official practice shuffles, changed dates, missing inventory, duplicate prices, quantity changes and calendar edits. Checking the exposed bookstore conversations also surfaced a partial answer to a combined status and contents request. Resolve this before the next larger replay.

## Contents and changes of subject

- A precise order lookup can ask about multiple facts. Read the purchased lines and the order's state together, or a planned pickup and an absent actual pickup. Refer if a required fact is missing. A request for the contents of a cancelled order is still about its lines. When a price has no unit basis, quote its stored label without multiplying.
- Resolve a change of subject to the fulfilling outlet even after a total. Distinguish sales or rental locations with public fields and no customer identifiers from transactions. Keep supplier and vendor relations private.
- The initial 20 combined checks passed eight. All 21 passed after corrections along with 70 receipt and payment checks, including mutations and privacy challenges.

## Shipping terms

- Distinguish the general offer of free delivery from the thresholds for a specific purchase. Return both the charging rule and the waiver for a general question. For a standard courier exception require the requested product words to be present in the applicable clause. Do not infer an exact-boundary fee from two open intervals.
- 194 direct checks passed across related policy, receipt and settings fixtures, followed by 22 HTTP tests including practice.

## Hard constraints on labelled packs

- A request for a large bottle matched the smaller one in a shop. Treat the label's actual dimension, pack type, purchase count and product exclusions as independent constraints. Filter all variants before pricing or checking aisle stock. When only a refill is listed at the requested volume, name that distinction without inventing availability at the requested store.
- A source may reuse one numeric column for grams and millilitres. Keep the explicit label unit, cross-check the amount and never exchange one dimension for the other. Also honor retirement and launch dates, distinguish a branch pickup feature from a pickup event, and confirm a named store's city against its actual row.
- Started at 18 of 38 new direct checks. All 108 pack and price checks passed. A further regression test caught the same direct-parent issue recorded earlier for outlet-specific groceries. Both catalog paths now share that check. The 27-test HTTP rerun passed including practice, stock, labels and changed records. Exposed bookstore replay attempted 21 of 21 factual turns with four referrals.

## Separate returns from the original sale

- Bind a referenced return or an unambiguous child of the referenced order. Match a named container, use the request and resolution dates in their own roles, and compare elapsed days to the source's clock. A private reason is never a public rule. A field-only request for that reason can be declined without forgetting which return the customer asked about.
- Only report explicitly stored points for one purchase or an explicitly public unit value. Never infer a reward from the subtotal or expose account balances. An exact first-person introduction binds only to a valid transaction reference, never a name or customer identifier.
- 20 focused HTTP tests passed including return state changes, duplicate cases, changed point credits, missing rows, cross-customer denials, order totals and both official shuffles.

## Locked run at 352fe24

- Passed 305 tests in 332.33 seconds. P 55/55 twice, language 114/114 and 29/29 pairs, development 108/108. The earlier 120-turn group is exposed. It scored 187/216 again with identical replies (82 full answers, 23 correct referrals, no observed fabrications). The third group of eight development businesses reached a reviewed 264/368 (116 answers and 32 referrals). The fourth reached 166/368 pessimistic and 169/368 literal from 51/368 pessimistic. Its remaining two severe errors include listing unrelated branches for an unresolved pronoun and a misapplied ferry rule. Keep the later groups sealed.
- Added a private schema perturbation experiment over 32 already exposed fictional databases (248 tables, 1,590 fields and 174 declared links). Compare the same 800 customer replies after each of five changes, checking for extra referrals and reviewing different answers. These are repeated observations and not a new holdout.

| Change | Identical | Newly referred | Other changes |
| --- | ---: | ---: | ---: |
| Permute columns, reverse rows | 789 | 6 | 5 |
| Also quote and change identifier style | 786 | 7 | 7 |
| Permute, remove foreign keys | 682 | 84 | 34 |
| Permute, use alternative field names | 768 | 24 | 8 |
| Permute, add prefixes and distracting columns | 785 | 9 | 6 |

- A direct structure-only comparison on these same public and transaction fixtures recovered 111 of the 171 visible links without foreign keys, with zero extra proposals. Measure both counts when changing inference. Some missing links may need to stay missing. Never turn an arbitrary shared identifier into a connection between unrelated tables.

## Stable product titles and public variants

- Prefer an actual product title over pack and abbreviated labels regardless of column order. Resolve camel case and dimension abbreviations consistently. Reject unresolved plural inventory inquiries. On a packaged product, a long label called full name needs explicit product, price, pack and title evidence and zero personal or staff indicators. Ordinary personal names stay excluded.
- Read variety, grind, preparation and roast separately. Rebind each line when two quotes are combined. Distinguish a listed availability flag from an inventory count. Quote stored final line prices without inferring the quantity basis, and describe their sum separately from payment. Resolve coupon rules against the exact promotion and distinguish the pickup deadline from the complaint window.
- 237 direct checks passed and the exposed packaged-goods replay covered 21 factual and 4 referral turns. The stock question that listed unrelated branches now gets a referral. 35 tests passed after polishing the answers, including both practice shuffles, two column orders and an extra staff table check.

## Structural join experiment

- Support distinctive natural keys and exact same-name references to unique columns, including when the named entity is not the last word in the relation. Alternate suffixes need the entity's name, compatible type, a declared unique key and no competing field. Existing declared references stay authoritative even if a parent is hidden. Reject ambiguous parents, cross-namespace guesses, incompatible keys and overlapping shorter paths. Composite branch inventory and price cells do not imply one is the parent of the other.
- The no-FK diagnostic now proposes 160 of the 171 visible original links with no observed extra links. Unknown relationships, unverified absence and payment completeness still require caution. This is structural recall on exposed fixtures, not answer accuracy.
- 52 tests passed including a price and stock update without declared foreign keys, ambiguous parents, duplicate keys, a hidden parent, practice mutations, transaction isolation and permission changes.

## Field perturbations

- Classify relations from the fields that are eligible to answer a question. Hidden staff annotations should never turn a rate into a calendar or an order into a staff record. Recognize partner sites, receipt ledgers and unit prices at purchase separately from current prices.
- 50 tests passed for field layouts, historical line prices and related flows. Rerun the structural matrix against fresh control replies from this commit, including dropped foreign keys and aliases.

## 26 December UTC · second structural comparison

At 2f4e263, 800 control turns and 4,000 equivalent questions on changed layouts ran through PostgreSQL and HTTP again, covering 32 previously seen synthetic businesses. Exact text comparisons include punctuation, alternative display names and missing optional details. They measure stability. A stable reply can still be wrong.

| Variant | Same reply | New referral | Other change |
|---|---:|---:|---:|
| Permute rows and columns | 800 | 0 | 0 |
| Quoted case and spacing | 800 | 0 | 0 |
| No declared foreign keys | 786 | 11 | 3 |
| Alternative labels | 796 | 3 | 1 |
| Prefix and add distracting fields | 789 | 0 | 11 |

All 11 changes in the last row picked the shorter product name in the presence of a staff column. Keep the stricter privacy rule. The alternative labels lost three responses to an order service inquiry. Without declared links several secondary events became competing booking headers and an unrelated general instalment rule appeared twice. Preserve referrals where a missing link prevents proof of absence.

## Public excursions

- Separate a destination from the bookable itinerary, scheduled departure and per-person price band. Filter age against the itinerary AND its rate, keep weekend adjustments visible and avoid unsupported group promises. A hypothetical private group question can resolve only against public conditions. Never answer from a personal group roster.
- Retain the question's threshold, status, date expression and requested public code across compatible turns. Resolve them again after changes. Apply strict inequalities before computing a minimum or sum. In the exposed stress examples the generated labels missed the cheapest eligible row and included counts of 10 and 8 for a strict greater-than-10 filter. Grade from the tables.
- 56 tests passed, including both practice shuffles, departures, age and group boundaries, altered requests and mixed-language context.

## Payment schedules and secondary records

- A reward, credit, incident or guarantee linked to a booking does not supply a second booking header. Recognize scheduled tickets with alternative order references. Ignore passenger rosters entirely. On the structural diagnostic this leaves 169 visible links, recovering 163 without a declared FK and no extra proposals.
- Without a declared link, answer on a payment schedule only when an exact single-column primary key and the same field point to a single eligible schedule and the amounts independently reconcile. Check identifiers, row visibility, sequence, currencies, lifecycle and every payment. Reject unvalidated declarations, a missing instalment, contradictory amounts and zero planned components. Even a question about one instalment needs the whole check on an inferred path. Never respond to an unresolved account-specific date or payment question with general EMI policy.
- A reference accompanying an explicit total-minus-discount calculation stays exact. 46 targeted tests passed.

## Public continuity and amendments

- The earliest owned public sessions recovered 25,560 seconds after registration, crossing several versions, without re-registering. All three dependent turns passed in 7.09–7.37 seconds. Repeat idle and overnight on the final version separately.
- For a change enquiry use the booking's dated change log and charge. The original total paid cannot answer a question about a modification fee. Compare planned and actual timestamps when the user asks, separate the public change deadline from cancellation, and label a sum of two customer-quoted figures explicitly. 14 direct checks passed, including no change, missing charge, action request and mixed currencies.

## Date-specific admission inventory

- Resolve event, class and dated seat at their own keys. Distinguish an event actually on a particular day from a filter on a named rate. Keep boundaries and category filters through subsequent questions, then recompute a comparison or sum from the user's quantities. Never infer adjacent seats, a real payment or the availability of a class from its price.
- 19 HTTP tests passed including the practice checks. A three-business exposed development replay answered 59 of 63 labelled factual turns with 12 of 12 expected transfers to a person. Four other turns stayed referred, covering one special request and an attempt to look up a customer history. This measures response coverage only. In the seating fixture the generated key assigned an available seat to the wrong class. Use the actual relation.

## Checkpoint 84d7d17

| Test | Result |
|---|---|
| Untouched practice with two permutations | 55/55 both |
| Language | 114/114, 29/29 pairs |
| Four development businesses | 108/108 |
| Exposed former holdout, 120 turns | 187/216 as before, 72/84 complete sessions |
| Eight-business transfer set, exposed development | 149 correct, 32 expected handoffs, 19 zero, no observed inventions. 330/368 compared with 264/368 at 352fe24 |
| Full pytest | 335/336. Block promotion until the passenger booking regression is resolved. |

- The newly excluded party roster also hid an actual passenger booking table. Another exposed replay lost two bus replies and one change-policy answer (more than one plan had a valid rule). Accept a booking primary key with visible lifecycle evidence and no participant-grain indicators. Keep rosters and personal columns hidden. Render separately scoped plan rules together, never choose a plan on the user's behalf. The change and booking probes were restored and the third-party question still reset private state.
- These experiments use labels generated separately for synthetic data. Verified join and arithmetic evidence takes precedence if the generated examples are inconsistent. Scores are development diagnostics. The second original set and both replacement sets remain sealed.

## Food orders

- Bind a portion to its actual product, active outlet and declared dietary label. A dish name containing “plate” must not turn a plate count into a different item. A kitchen's active status and seating capacity do not imply currently available seats.
- Quote base amounts separately. Use dated adjustments for the correct SKU only. PostgreSQL projects a closed type for recognized short pricing labels, excluding the underlying free text. Do not read order notes, payment instruments or staff content. For a historical price check the local order date and reconcile the adjustment with the charged unit amount. Refer when per-piece comparison lacks a piece count. “All veg” is not proof of vegan ingredients.
- Confirmed 100 direct checks on menus, bus bookings and admissions. 56 tests passed through the targeted suite including restored booking history, two scoped rescheduling policies, denied private fields, practice permutations, mutations, billing and settings.

## Regional price cards and guarantees

- Compare active services at the base rate separately from rates obtained with a known city multiplier. Resolve an estimated duration for the specific service and city. Never supply a missing multiplier of one. Report the booked final charge from the original record separately. Distinguish an expired or void guarantee from a general guarantee policy. A compound setting can supply currency, timezone and the reference date only if the whole string contains just these known fields.
- Keep a middle cancellation penalty with the surrounding full and no-refund rules, even if that middle clause has no refund keyword. Reject overlaps, unclear endpoints and unscoped exceptions. Conditional arithmetic explicitly assumes full prepayment.
- 127 direct checks and 48 targeted tests passed. Two exposed business replays answered 21/21 and 19/21 labelled factual cases and referred 8/8 designated transfers. The two food requests requiring a payment instrument or a missing pack denominator stayed referred.

## Exact references supplied together

- Do not extract an independent number from “ref” embedded inside a longer identifier. In the explicit first-person customer-reference format, a supplied account code is an extra equality constraint on an exact transaction request. Its column is never projected. It is not an alternate key, identity proof or authority to read another booking. Require one matching record and reject ambiguous declarations.
- A follow-up asking for a different personal transaction without a new reference clears the old context. 63 targeted tests passed, including a shorter potentially colliding identifier, conflicting customer code, no reference, private history, third party and practice mutations.

## Hired equipment and returns

- Bind a quote to the product and daily rate. Check maximum days and reconcile branch inventory independently. Discontinued products, explicit zero stock and absent records are three distinct conditions. A waiver exception can override a catalogue flag. Reject duplicate or impossible availability cells.
- For a single return, use the recorded fee and the actual timestamps. Check grace periods against active policy and settings before explaining lateness. Damage report estimates never substitute for final charges. Keep report descriptions private.
- 35 direct probes and 59 targeted tests passed, including edits to stock, conflicting grace windows, wrong customer references, unit rates that changed after purchase and a changed subtotal. One generated expected answer claimed a product was unavailable despite four available units at a named branch. Prefer the live joint evidence.

## Travel terms

- Resolve boarding, baggage and pet questions against current published FAQs before a timetable fallback. A hidden notice of suspended service in one generated set remains a referral even though its key requests the notice. A weather exception is not a general operator cancellation rule.
- Validate percentage, cap, scope and time interval together. Structured status schedules can supply a compact eligibility clause via a restricted vocabulary checked in PostgreSQL. Refer at disputed endpoints, on conflicting percentages, unrecognized conditions and incomplete statuses. Distinguish a question about a recorded refund in Hindi from an instruction to issue one.
- 55 direct checks and 38 targeted tests passed. During review a route with named terminals in a separate table incorrectly expanded to all sailings on the date. Restrict the simple timetable fallback when endpoint or route binding fails.

## Ordered routes and passenger fares

- For a network with separately keyed stations or ports, routes, assigned craft and departures, bind origin and destination in order. Resolve the service date locally. Report actual and planned times separately. A minimum passenger condition on a scheduled route is distinct from sales on one departure.
- Recompute combined fares from the user's ticket classes and counts each turn. Check active dates, per-passenger basis, base fare, discount and the vessel class. Read a past passenger count, recorded rate, payment and refund from its exact booking. Do not use today's fare to reconstruct past spend.
- 127 direct checks passed across routes, settlement and policy fixtures. They include re-priced baskets, reversed travel, changing active dates, midnight offsets, missing actuals and hidden terms.

## Locked run at 4032713

- All 352 tests passed. The unchanged practice pack scored 55/55 on both orders, all 26 sessions. The slower practice p95 was 309 ms. Language scored 114/114 with all 29 paired contrasts and development scored 108/108 across all four businesses. Local timings include harness and host load. They are distinct from public latency.
- On the 32 previously exposed development businesses there were zero wire errors and 128/128 labelled referrals. The first two sets attempted 145 and 146 of 168 factual questions. The next two had 149 and 160 reviewed correct answers respectively out of 168, with 330/368 and 352/368 points. The latter improved from a strict 201/368 at 84d7d17. Checked rows rather than trusting reference prose, including a wrongly assumed city multiplier and an explicit positive camera stock count.
- The exposed three-business holdout replay stayed at 187/216, 82 factual successes, 23 expected referrals, 15 misses, 72/84 whole sessions and no observed fabrication. The original blind result remains on record.

## New transfer experiment

- Prepare two independent eight-business development groups from invented data through Adaption. No organizer prompts, examples, database content or solution code are supplied. The first covers retail, the second service businesses. Use the pinned 4032713 implementation for all first runs. Keep the remaining blind material sealed.
- First retail results before adaptation were much weaker. 69/168 factual attempts and 31/32 required referrals. Strict manual review counted 43 supported replies, 31 correct referrals, 120 zeroes and 6 risky assertions (117/368 literal, 99/368 pessimistic). This is an exposed development set going forward.
- First priorities are changes to the requested variant, missing antecedents, discounts versus store-level prices, and multi-part questions. A branch existing is not evidence that a given item is in stock there. A policy about cancellations cannot answer a future reschedule request. An itemized receipt and order status may be asked for together. Apply changes by structural role and meaning, never by a sample family or case name.

## Private structure audit and service baseline

- For the same frozen run, the separate newly generated service group had 35 factual attempts across 168 labelled questions. Reviewed C18, H30, Z144, eight additional potentially misleading answers on a strict interpretation, 66/368 literal or 42/368 pessimistic. Examples include reporting a list price without addressing a premium and overlooking an explicit pack size. A complaint about a lost package and a request for a future reopening date need a referral.
- A scan of the first 40 exposed schemas revealed a class-booking table with a code key falling through to an offering. No direct disclosure was observed. Add a final structural check for individual transactions before allowing any public projection. Rerunning that scan, plus the eight service databases, left only reviewed public fields such as course session references and an equipment store address. Thirty structural tests passed.
- At 4032713 the 800-turn control and 4,000 structural variants had exact equality for all row-order and quoted-name changes. Removing declared keys produced 790 identical replies, nine new referrals and one shortened response. Alternate field names yielded 792 identical, one new referral and seven changed labels. Extra context fields yielded 789 identical with eleven changed labels. Each of these is a comparison against the original control for the same questions.

## Requests without a resolved subject

- Require a product for inventory questions even if the city resolves. Bind a neighbourhood label on a branch to carry location across English and Hindi questions about separate facilities. Keep forecasts of reopening and rescheduling, and claims for personal compensation on missing goods, separate from ordinary published hours and general policy questions.
- 16 targeted tests passed on PostgreSQL and language checks. A direct run through 131 existing location, policy and session probes also passed.

## Retail labels and descriptive questions

- Match fit and season even when the descriptive fields live in separate parents. Apply lifecycle and support status to every row of the selected product. A family base price is not evidence that a particular selling price is discounted.
- Compare quantities in the same physical dimension, including quantities printed on variant labels and independent specifications like gsm and sheet count. Reselect siblings from the current database on a size change. Preserve only the customer's words. If another family's size or a different dimension would be needed, refer.
- Direct PostgreSQL checks passed 327 existing and new assertions on selection and context plus 22 checks covering the new dimension logic. The 34-test HTTP subset including the private practice set, its mutations, paired language and development scenarios passed.

## Stock selection and eight-hour continuity

- Distinguish gross on-hand units and explicitly reserved units from a net available quantity. Reject unknown or inconsistent holds. Apply budget and confirmed stock before ranking. For a sparse multi-option listing, report known quantities and missing coverage independently. An unobserved single cell or incomplete total still needs a referral.
- Direct PostgreSQL probes passed 215/215, including duplicate inventory keys, impossible reservations and a change in the cheapest available product.
- The public origin resumed all three owned conversations 28,815 seconds after the night registration without another connect. Worst chat was 7.552 seconds. These registrations survived a deployment change. Repeat the test on the selected release.

## Scope and calculations on a receipt

- An amount on a current product listing is never proof of the amount paid on a particular order. Read that order's lines, compare recorded quantities, rates, discounts and totals, and keep fulfilment dates distinct from completed deliveries. Re-query the selected lines when the customer changes the item or asks a follow-up. Without an order context, do not turn a historical price query into a new quote.
- A named shop uses its own shelf price. Show a catalogue percentage separately when the source only lists the undiscounted amount. Apply that percentage before filtering and ranking catalogue prices, without taking another reduction from an effective rate. A store marked open cannot establish a future opening time.
- Targeted HTTP runs passed 25/25 tests for store rates, location context and stock, then 48/48 for historical transactions, privacy, practice and synthetic language/development. The order probes included a changed line quantity, a changed current catalogue price, partial fulfilment, fees and mixed status and contents requests.

## Metered services and billing

- Treat the billing unit, turnaround and pickup zone as independent facts. Calculate a minimum weight or round upward only with an applicable rule. Show the cutoff condition on express quotes. Look up a historical receipt separately and reconcile its itemized amounts before answering.
- At 9082196 practice remained 55/55 in both orders, language 114/114 and development 108/108. The full tests found a receipt regression when the source only records final prices. The broader conversation replay found an entire booking being treated as a line item. Both are now covered by tests. All 86 targeted PostgreSQL probes and 46 HTTP and unit tests passed after both corrections and the service additions.

## Screenings and timed hire

- A scheduled performance has independent work, format, price, room and timing facts. Apply the duration and price comparisons together. A premium surcharge stays separate from the base price and a group reduction only applies to the stated basis. Local date, title fragments such as “tomorrow” and booking status have regression tests.
- Keep the general ban on payment-card tables. A duration tariff named a rate card must have a numeric price, model or service identity, duration, named plan and a closed set of public columns. Any extra field disqualifies it. Combine active models, actual rentable units, enabled locations and offered plans before comparing tariffs. Count a historical waiver separately and avoid treating a refundable hold or a booking marked closed as payment.
- New service, screening and vehicle-hire scenarios each answered all 21 factual turns and referred 4/4 on PostgreSQL. This is coverage after development, not a perfect accuracy score. One generated key violated its own base-price limit. Two generated keys made inconsistent assumptions about rounding after a grace period. The system states the whole blocks and flags an undefined remainder. Targeted tests passed 17/17 then 52/52.

## Classroom, service desk and delivery evidence

- Keep course capacity, session times and customer registrations separate. Treat a missing start and an untracked seat count as unknown. Only recognize a closed vocabulary of skill levels in an attendee group field, filtered by PostgreSQL. A prior customer's discount does not generate a new quote. This cost two attempted answers on a synthetic set whose expected public discount was copied from a private adjustment.
- Match the device, repair part, valid cover and historical charge separately. Only an exact public device-price request can disambiguate a product name containing “mobile” from a contact request. A similar product in another city supplies no stock evidence. Re-price every line from the customer's specified items when adding VAT or another part.
- Distinguish a hub's activity from its dated delivery windows, and a current free-delivery rule from recorded delivery charges. Only a single scoped order can show redeemed points. No balance reads or redemption actions. Re-apply active location and available inventory when resolving an earlier price winner.
- The classroom and practice mutation subset passed 52/52. A separate service and integration subset passed 99/99. The final delivery and stock probes passed 209/209 on PostgreSQL plus 22/22 targeted tests including order and settings isolation.

## Delivery promises and event venues

- Match a shipment to a directed route and a live service tier. The published maximum weight, prohibitions, COD handling terms and estimated or guaranteed window apply independently. Keep redirection attempts distinct from replacement shipments. A one-letter tier code could match the possessive in “what’s”. A regression test now covers it.
- For venues, compare the customer’s party size to the requested seating layout. Keep equipment included in rent separate from optional extras and test hall applicability by complete IDs. Treat percentage points as a subtraction and only apply the new cancellation rate when the exception is satisfied. Conflicting boundary clauses go to a person.
- Distinguish planned and actual setup, event and teardown times across midnight. Keep the selected event milestone through the next turn. Re-evaluate a comparison after asking about one add-on, and show a conditional total when GST is stated for venue rental but add-ons are unspecified.
- Each synthetic scenario attempted 21/21 factual turns and referred 4/4. Independent PostgreSQL variants passed 65/65 probes including a changed price, an inconsistent customer quote and conflicting policy intervals. These scenarios are exposed development data.

## Checkpoint 0b52091 and retail follow-ups

- The pinned build passed 409 tests and both shuffled practice runs (55/55, 26 complete sessions each). Language scored 114/114, including 29/29 determinate pairs. Development scored 108/108. The initial holdout is now exposed. Its replay stayed at 187/216 with 72/84 complete sessions. Two receipt regressions recovered their previous totals. The 800 exposed transfer, open, variety and generalization turns had no new misses relative to the previous build.
- Among two sets of eight new development schemas, each with 168 factual turns and 32 referrals, manual review of this revision scored retail 257/368 pessimistic (260 literal) and services 360/368. Service answers state charge lines separately from unverified payment and do not invent partial-block rounding. A mapped order status or a generic policy that left the decisive question unanswered did not earn a correct fact. Generated keys were checked against the source, including discrepancies in arithmetic, excluded options and missing actions. Scores reflect a single reviewer's interpretations, with repeats and prior exposure, and are not a blind result.
- In retail follow-ups, reconstruct every line from user selectors before evaluating spend. Require a common currency, apply strict and inclusive cutoffs separately, retain exceptions and refuse another route or an unresolved boundary. Store the requested quantities rather than computed prices. Check ambiguous ranges against all sides of a numeric cutoff.
- Treat edition, language and format as distinct constraints. Keep the family name when changing language, filter the configured player range, rank before looking up the selected shop, and only use an active, dated code linked to the quoted item. The combined regression subset passed 53/53 tests.

## Product qualifiers, service coverage and separate inventories

- Product dimensions can limit the answer even when the same number also looks like an order quantity. A 21-gear request used to include an 18-gear option because "gears" matched both titles. Intersect explicit measurements and require agreement with structured counts. Reapply them when ranking. Remove duplicated family prefixes.
- Recheck accessory fit against a directed original family link. A standard service fee is different from a quote for a specific job. No other customer's service job supplies that price. Check service hub status and same-invoice exceptions for assembly and fee terms.
- On a business that sells merchandise and runs events, calculate seats from the class, stock from inventory. An overall stock field and a partial set of outlet balances are not additive. A store-specific question still requires a store-specific row. An inactive product with no current variants can still have a public catalogue entry.
- Past exchange requests follow a customer's scoped receipt, matching the original variant rather than the requested replacement. Distinguish completed orders from lines actually marked delivered. Reject duplicate exchanges that cannot be distinguished. Keep free-text order notes private.
- The targeted database probes passed 87/87. HTTP retail replay gained 40 attempted facts over 0b52091, now 163/168, with 32/32 required referrals and zero contract failures. Two outlets lack stock evidence and one private note question plus its two dependent turns remain referrals. Keep those protections in place. Two subsequent wording refinements make zero stock and requested materials clearer. Recheck the full pinned build before another blind evaluation.

## Replaying checkpoint 94339b6

- Both practice schedules scored 55/55, language 114/114 and development 108/108. No replies changed in the other five 200-turn development sets or on the already exposed first holdout. Manual review of the retail set scored 162 supported facts, 32 appropriate referrals, six misses and no observed fabrications (356/368). One attempted answer to an ambiguous product question did not earn credit.
- The full test run found three regressions out of 453. Two shopping-list calculators shared a session label and one could intercept the other’s follow-up. Separate them, retain the tax calculation they share, and rerun totals after changing an item's price. Asking whether a location is active has to check its status even when the name of the city is known. Test both “where” followed by “still active” and a direct switch from a branch charge to branch status.
- After the corrections the affected subset passed 43/43. The new aggregate practice replay saw the same responses in two different schedules with no missed checks. It is a repeatable first pass. Detailed semantic grading still takes place against the local key and evidence.
- Public operations check on the previous deployment used three synthetic sources and identical session names. Three follow-ups after 28,889 seconds resolved to the respective subject on each source. The slowest took 7.54 seconds. This is an observed idle test. A cache can still evict state.

## Checkpoint 6fe4d92 and the second blind test

- All 454 automated tests passed. Both practice runs scored 55/55, language 114/114 with all 29 determinate pairs, development 108/108. The 1,200 exposed development turns and 120 previously exposed holdout turns were unchanged. All 92 public runtime files matched the release package after deployment. Three earlier sessions survived the change. Three new connections and their 15 test turns passed.
- The next blind run on three different synthetic PostgreSQL businesses was poor. A single strict review gave 6 supported complete answers, 22 appropriate referrals, 91 misses and one unsupported label across 120 turns. That is **31/216** pessimistic, 34 if the mislabelled date is a zero. All 120 responses met the wire checks. Only 25 of 84 sessions passed. Several generated keys requested private customer history by name, sometimes in conflict with other labels. Leave the full denominator unchanged. No such key should change access expectations. Quoting both sides of a time boundary without resolving which one applies received no credit.
- The main engineering problem is compositional. The service often answers one part of a question or mistakes a noun in a policy for evidence about a requested item. More important, mapping a scheduled service to a delivery date made an unsupported claim. A rescheduling question with payment context received a payment amount even though payment cannot prove arrival. Review third-party markers before reading any history. Distinguish the purpose of an event before naming a date. A request about a particular reduction needs evidence of a reduction.
- These three businesses are now development data. Use separate schemas with changed referents, language, amounts, timestamps, missing values and contradictory flags to test each repair. Never relabel these three as blind. Keep further unseen checks separate from this replay.

## Multiple setting values in one turn

Compound public terms must resolve every requested field. Look up the advance booking window, the explicit default adult rate and tax as independent facts. Treat a disabled cash payment option as a decisive negative. An enabled setting alone cannot prove that a particular order qualifies. A currency amount supplied with a payment question must not route to a similarly numbered order. All 18 affected configuration, inventory and carrier tests passed. The earlier subject and milestone changes passed 33/33 targeted tests.

## Courses, activities and dated sessions

- Distinguish the public activity from its scheduled meetings, individual enrolments and a member's pass. Resolve a class by its label or code, convert its meetings into the business time zone, and check the selected date, status, advertised start and actual start separately. Use a public instructor label only when the business publishes one explicitly.
- Count each distinct course once when asked about combined durations. When the question asks about seats, check that total less occupied and held agrees with any separate free count. Full, cancelled and postponed sessions do not contribute usable seats. Keep only user-supplied date and time constraints. Insert another meeting and change occupancy between turns to test that the next reply still uses the requested meeting and its current state.
- The first HTTP subset passed 17/17. The expanded calendar checks passed 38/38 against PostgreSQL. On the hosted checkpoint, three independent sources resumed their own topic after 1,236 seconds idle. The slowest reply took 7.53 seconds.

## Ticket inclusions and receipts

- Rank ticket products after checking active periods and requested inclusions. A school concession can win a question about all advertised tickets. It is not a standard adult price. Show what an ordinary admission option costs for a family only if the child-age rule and its conditions support the calculation. Check reassigned activity references, changed prices, new conditions and an inactive rule. All 19 database probes and 15 HTTP tests in the ticket and calendar subset passed.
- Calculate historical unit price times quantity, less each line discount once. Keep the order-level delivery fee, enrollment charges and payments on their original rows. Two equally priced activities are two charges. A payment void with zero received and no deposit is distinguishable from a refund. A no-show or cancellation on its own does not prove a particular balance. Where line, item or order totals disagree, refer the unsupported sum.
- Rechecked a change of topic after a customer's receipt. A general question about which activities need advance booking, or a new party's cheapest admission, should not silently inherit that receipt. The monetary HTTP subset passed 19/19, then all 27 extended statement checks and three statement HTTP tests passed with the revised scoping.

## Relative times and guest policies

- A cancellation question can be answered incorrectly if one word such as “receive” selects only the more generous of two refund rules. Evaluate complementary time conditions before breaking a tie using vocabulary. Normalize stated units and written numbers. Require consistent anchors and thresholds. A gap or overlap at the requested point is a reason to hand off. Apply a late-arrival threshold without promising that a discretionary move will happen.
- A whole public question about bringing a guest may use the word “friend”. Accept only a bounded policy vocabulary, read public terms alone and require the requested membership tier. A reference, private subject or requested action cannot use this path. The broad action guard still applies to customer demands for a refund. Keep third-party history out of every answer.
- All 25 targeted PostgreSQL cases passed, including the exact boundary, an inconsistent new rule, unknown tier and an unrelated order in the previous turn. The selected policy and privacy HTTP subset passed 54/54. The fresh language and development replays scored 114/114 and 108/108.

## Shops, public listings and shopping lists

- Distinguish a shop's opening date from today's hours. Compare daily capacity to a strict or inclusive bound without substituting seating capacity. Count active locations independently of a previous selection when the question asks for both. A branch can be inactive even when a product is assigned to it. Reply with the listed price and location status. A catalogue link alone cannot establish a stock balance.
- Keep category and price in compound answers. Resolve explicit care requirements before a fragment of a product or category name can consume the same word. A new list in a city must not retain a previous single product. A location change after a list likewise needs a fresh scope.
- Distinguish quantities from package sizes on multiple items. Resolve each independently and repeat the calculation from user-supplied selectors on follow-up. Test price changes, ambiguous package sizes, inactive sites, unsupported fees, and new shops. The latest shop, checkout and location probes passed 119/119. The HTTP subset passed 45/45.

## Checkpoint 2984b01 and new language diagnostics

- The pinned archive passed all 475 tests, both 55/55 practice schedules, 114/114 on language and 108/108 on the four development databases. In the 1,200 exposed business turns, 1,199 replies stayed the same and one price reply gained the verified inactive location status.
- Previously opened holdouts remain development cases. On the first replay the review found 82 complete factual answers, 23 expected referrals, 15 misses and no identified fabrications, giving 187/216 and 72/84 complete sessions. On the second it found 66 complete answers, 24 expected referrals, 30 misses and no identified fabrications, giving 156/216 and 60/84 complete sessions. Those 30 include 22 history requests identified only by name, seven requests for staff names without an explicit public listing and one refund demand. Keep the ownership and employee disclosure limits.
- Adaption generated 4,403 variations from the 48 exposed fictional businesses. Only fictional questions were used. An in-memory diagnostic changed one turn at a time and kept the preceding customer constraints fixed. Of 3,285 variations where the original received a factual response, 1,723 yielded the same reply at this checkpoint. Another 33 variations of 762 expected referrals received an answer. Review meaning by hand before adopting grammar changes. A rewrite can change intent, and this simulation cannot grade facts or validate SQL.

## Script, ownership and time words

- Map a controlled Hindi and chat vocabulary outside reference spans, retain unmatched names, and handle combining marks in names attached to a history question. Check action language and disputes before retrieval. Targeted privacy, language and interpreter checks passed 147/147. Explicit requests for an actual future outcome, changes and delay investigations must not receive a price or status.
- “What did I buy” can require a receipt. “What was my status” and “what was the total” do not. Carry past-tense line price questions to the referenced receipt. Quantity, unit charge and line discount come from that receipt. Check the original item on an exchange, and count any other service tickets for that purchase. The receipt subsets passed 18/18 and 33/33, including a retest after two planned pickup questions lost their reference binding.
- Bind the amount of notice to the event and comparison. A request for 16 hours or more can cross a boundary even if a request for strictly more than 16 hours does not. Keep cancellation by an operator separate from a missed performance. The after-departure counterexample exposed a fallback that returned several pre-departure bands. Corrected it and verified all 18 tests in the HTTP policy subset.
- The in-memory diagnostic now hands off all 762 rewrites drawn from referral turns. On the other 3,285 comparable rewrites, 1,927 yielded identical replies after the first interval pass. No original reply changed in the 1,440-turn check. These are checks on previously seen cases. Further reserve databases remain sealed.

## Budgets, pack sizes and quantities in mixed-language requests

- A second tokenization for energy ratings discarded a Hindi price ceiling. That could multiply a listed price by the budget instead of applying a filter. Apply one grammar to both readings, keep the plus signs of A+ and A++ distinct and check monetary markers before permitting multiplication. Cover strict and inclusive bounds below, above and at equality, including decimal, Indian grouped and Devanagari numbers. Preserve identifier tokens even when their suffix looks like a comparison.
- Resolve an explicit new quantity in a follow-up, including a number of copies, packs or additional items. Keep a size in millilitres, grams, inches or paper weight separate from the quantity to buy. A new order value after asking about delivery is a hypothetical shipping calculation, not a request to buy that many products. Check the resulting price, stock location, inactive status and delivery eligibility against their own facts.
- Saw 196/196 developer database checks pass, then passed 56 tests in the extended shopping and inventory subset and 68 language and comparison tests. A follow-up run over all 1,440 original fictional messages produced no changes. Out of 3,285 comparable rewritten questions, 2,227 now have the same reply, with 762/762 of the expected referrals still referred. Remaining differences include actual changes in the question, including asking for local rather than catalogue prices.

## Arithmetic across follow-ups

- Checkpoint 5acd621 scored 55/55 on each practice schedule, 114/114 on the language pairs and 108/108 on the development databases. A name on a question about a prior customer's status or bill now triggers the same subject check even when there is no word for the original transaction. Limit the paper-stock exception to printing contexts.
- Distinguish “A minus B” from “subtract A from B”. Resolve the references again before every step, require the same currency, keep each kit charge with its booking, and preserve the choice between an invoice total and base plus tax across a request about a new invoice. A rejected refund cannot be treated as an approved payment based on an amount alone.
- A request to add a paid amount to the current figure needs an earlier measure and a complete mathematical expression. An instruction to add a payment to an account is a referral. The direct probes passed 139/139 and the HTTP subset passed 56/56 after tightening the read-only calculation grammar.

## First run on three more businesses

- Pinned 1857950 after 543 tests, two 55/55 practice schedules, 114/114 for language and 108/108 on the four development businesses. All 1,200 responses on the six exposed business groups stayed unchanged. The two previously opened private sets remained at 187/216 and 156/216 on replay.
- Locked the candidate and the new reserve manifest before review. The first run used three fictional businesses, five workers and seed 117. Archived response digest `bf4493ddc6e77fd86e9d6c9c0f5103aa6112fbedf73a007a623eeca8cea37e12`. Inspected the actual answers against their rows. At 45, 33 and 36 points, the total was **114/216**. Of 120 turns, 47 received complete facts, 23 of 24 expected referrals went to a human, 49 missed and one was penalized. 46 of 84 sessions passed. No wire failures. Local p95 was 85.9 ms and the maximum was 186.4 ms. Counting a membership fee in place of a service rate as wrong rather than invented would give 117. Both are below the goal.
- The new failures include ranking incompatible units, answering a stock minimum with a price, giving a status for a complaint about an unresolved delay and resolving a location without the requested area. Improve these and exercise item counts, policy conditions and payments on altered schemas. Preserve the denominator even for synthetic requests for other customers' details, unverifiable discounts, and shipment facts that conflict with their proposed answers. Future runs here are development. Three additional businesses remain sealed.
- On the original 48 exposed businesses, the language simulation reproduced 2,261 of 3,285 factual replies after changing one question at a time. With the same rewrites applied to whole exchanges, 2,138 matched. Both runs handed off all 762 variations of expected referrals. Clearing every frame on a miss broke some legitimate follow-ups and still left other failures. Check unresolved references through the wire boundary before changing memory. Adaption's meaning checks use only the two versions of each fictional question. They are diagnostic votes, never the answer key.

## Service rates and directories

- A shop can sell one-off work and monthly access through two different catalogues. Filter the requested kind before ranking, keep recurring charges labelled and reject a cross-period comparison without an explicit basis. Do not treat a word inside the outlet's name as an independent filter. Recheck ties, availability changes, false and unknown plan benefits. The pricing subset passed 65/65 HTTP and component tests.
- Separate a public list of locations and their cities from a question about someone else's city. Request only the specified geographic level. Distinguish a request to investigate a stalled order from a status check. Retest on a changed location, a missing area and multiple attempts to attach a private subject. The HTTP, location and scope subset passed 41/41. The new directory and delay probes use independent fictional data.

## Compare inventory in units

- Rank confirmed stock using quantities, explicit holds and active locations. Include tied stores. Retain the distinction between the lowest listed value and the quantity at an unreported store. An absent stock row for an individual store still leads to a referral. Only subtract the restock point of the same stock entry and do not guess whether a nonzero reservation changes an ambiguous threshold.
- Apply stock and currency limits to their own fields. Repeat them on follow-up instead of saving the list of matching products. A book search with “stock, under 1,300 rupees” initially became a count filter and lost two follow-ups. A new request for all stores initially selected the previous outlet. Both now pass along with 108 direct checks. The extended subset including two simultaneous limits, unit-price versus selling unit, category counts and changed evidence passed 60/60 tests. The 1,560-turn original replay in memory lost no replies.

## General conditions and account questions

- Checkpoint e1dec0f passed both practice runs with 55/55, the paired language suite with 114/114 and the development suite with 108/108. The separate 1857950 socket experiment completed 6,000 turns in 4,080 sessions across 48 local PostgreSQL databases. Zero wire errors. Median 28.9 ms, p95 53.5 ms and maximum 196 ms. Among the 4,403 rewrites, 2,172 of 3,340 comparable factual responses matched and all 762 expected referrals were referred. Two model checks agreed on equivalent meaning for 4,331 pairs. Requiring agreement for every earlier rewrite in the session left 4,316 variations and 2,138 matches in 3,259 comparable factual responses. These are stability checks on exposed material.
- Customer-facing policies may use a relation name that sounds private. Only admit an explicit policy, rule or FAQ directory with a closed set of columns, no personal key, a recognized body and the usual visibility checks. Even an unknown scope column removes that directory. Exercise conflicting terms, a future effective date, inactive conditions, an undisclosed express-delivery change, store credit as a policy versus an action and unrelated rules that share an action word.
- Read both applicable shipping bands and the cancellation clause for the actual order state. Keep a before-dispatch requirement conditional. A pending payment is not determined by the cancellation rule on the previous turn. A novel field label initially hid a clause in the independent fixture. Added the structural alias and tested a changed payment state and contradictory shipping lines. The 40 direct probes and 105 tests in the extended policy subset passed.

## Counts on a receipt

- Reconcile sale-time prices, contents and status for the same reference. Distinguish dispatched units, lines with a nonzero shipment, ordered quantities and confirmed delivery. Scope a requested title or category to the order's lines and require a clear relationship from that line to a delivery. Check the order reference on the shipment too. Rehearse a wrong parent, partial dispatch, changed sale price, unknown ship count and delivery without an actual date.
- In the exposed synthetic set a proposed key disagreed with the data. The order has three lines, 13 units ordered, 12 shipped and one shipment in transit. Grade the dispatch against the rows. A delivery claim based solely on that in-transit shipment would be unsupported. After correcting an import collision, an unrecognized quantity modifier and a hypothetical rule following a receipt, the focused 33 tests passed. Four more factual responses in the 1,560-turn in-memory replay, no earlier response lost or changed.

## Combined estimates

- Bind each quantity to its own public offering and recover current prices on a follow-up. Distinguish Hindi “do” as a quantity from the English auxiliary, and “Plus” within a tier name from arithmetic. Keep the billing unit on each recurring fee and on the combined total. Do not add a monthly fee to a one-off charge. Require two distinct active locations for a hypothetical one-at-each estimate and leave availability explicitly unconfirmed. An appointment is no proof of current service coverage.
- An ordinary base price may fill two price roles. Do not conclude there is no discount by comparing that column with itself. Do not present a subtotal as including freight or tax, or apply a labour discount to a price with no labour breakdown. The first implementation interfered with credits and outlet rates. Both have separate evidence paths again. All 54 price, checkout and mutation tests passed. The in-memory replay gained four combined estimates and lost no prior answers.

## Follow-ups when a lookup fails

- At c1c6aa6 practice was 55/55 on both schedules, paired language 114/114 and development 108/108. No changes in 1,200 prompts on the 48 existing generated businesses. Exposed replays on H0, H1 and R0 scored 187, 156 and 198 of 216. The R0 breakdown was 87 factual answers, 24 appropriate handoffs, nine misses and no fabrications, with a worst business of 62/72. All 120 responses met the wire checks. These scores include review of previously exposed mistakes.
- Stage a volatile unresolved marker when the user selected a new subject but no supporting evidence was found. It contains no failed reference or other failed filter. Do not expand “which of those” into all active items. Retain ordinary user constraints on a missing attribute of the same subject, including a failed field on a receipt. The alternative of clearing context for every miss lost valid continuations and sometimes changed the item family. Corrected the fast diagnostic loader to interpret string booleans like PostgreSQL, then reran the fast baseline from the same commit.
- Keep both scopes in mixed-script comparisons and follow-ups on a subset. “Se” is not always the start of a route. An unscheduled route became shortest when one rewrite dropped “scheduled”, so a student fare on it cannot be recovered from the earlier choice. Distinguish physically held from borrowable copies, keep a quote hypothetical on an existing print job and recheck quantities on a shopping list joined by both “and” and “plus”. All 349 direct probes passed on PostgreSQL. Retain the full HTTP rerun as a separate gate.

## Stock at two distinct sites

- The full HTTP regression run at c1c6aa6 passed 563 tests and found one failure on three quantities linked by mixed conjunctions. Checkpoint 93f29ca corrected that split. The new selection tests also require each site selector to resolve to a distinct current location before summing stock at “both”. Re-read both values, rotate the selected pair, and test an unknown site or missing inventory row with a third distractor store. All 55 targeted tests passed, including the mixed cart. The 1,560-turn original diagnostic replay held and all 762 required handoffs were preserved on the paraphrases.

## Locations, schedules and status

- Separate a branch's opening date, weekly hours, listing status and acceptance of new orders. On “which opened first” rank the requested selection before attaching the city. On “the other one”, repeat the pair comparison with the newly read dates and switch only when exactly one alternative remains. Moving a branch's start date in the fixture reverses the answer. A short ambiguous comparison between opening hours and historical dates needs disambiguating evidence.
- Recheck an inactive branch against the customer's earlier surcharge filter. Distinguish hosting events from scheduling one today. A charging point can be marked functional even if there is no evidence that it is free. Tests cover both directions, weekday/weekend schedules and mixed-script questions. The 44 focused tests passed. No response lost in the 1,560-turn diagnostic and three brief city answers now state the relationship explicitly. The 4,403-variation chain diagnostic preserved 2,252 of 3,340 factual wordings and all 762 expected handoffs.

## Shopping quantities and release decision

- At 6ecb9ee the isolated full suite passed 588 tests. Practice reached 55/55 under both schedules, language 114/114 and development 108/108. The 6,000-turn PostgreSQL paraphrase run had zero wire errors across 4,080 sessions. For the 4,403 rewrites, PostgreSQL and the fast replay agreed on both the original and rewritten responses. This checks the replay method. Agreement between two replies is not a correctness grade.
- Separate a requested pack count from a pack size, a model identifier and the auxiliary “do”. Check price limits at equality, bind an excluded product even in mixed Hindi and English and distinguish store availability from a price. Reject a negative quantity before the sign can disappear during tokenization. The 22 focused shopping tests passed, including changed prices. The 1,560 original prompts were unchanged. Review of the rewrites caught a daily rent bound between a currency amount and “se kam”. The comparison now keeps the unit and handles strict and inclusive boundaries with distracting higher rates.
- With the shortened release window, prioritize a pinned full test run, untouched reserve, public verification and narrated demonstration over further tuning on exposed examples. Keep the benchmark summary within the organizer's README limit. Use the extended evaluation notes for methods and limitations. Preserve the tested runtime digest across documentation changes and compare it on the deployed revision.

## Hosted response headers

- Deployment a56453f matched all 100 source files. Both practice schedules scored 55/55, language 114/114 with both sides of the 29 pairs, and development 108/108. In a clean public clone, uv installed the lock and 317 unit tests passed. The hosted rehearsal passed all 45 development turns across three independent PostgreSQL sources, followed by 144/144 turns with deliberately reused session IDs across businesses.
- Normal answers and validation errors used private, no-store. Parsing errors were generic and free of submitted values but inherited the platform cache policy. Route errors, duplicate fields, wrong types, oversized requests and the overload and timeout paths now use the same wrapper for the response headers. Exercise both paths directly and repeat the external checks before recording. This change affects transport only. The answer engine is unchanged.

## Frozen reserve and corrective work

- At f552353, full local gate results were 55/55 on both practice schedules, 114/114 language, 108/108 development and 1,100/1,100 load checks. Five of 593 tests encountered fixture-owner or worker startup timeouts under memory pressure. All 15 tests in those modules and neighboring modules passed in a clean isolated rerun. The public deployment passed 45/45 development turns, 144/144 cross-business session turns and 168/168 topic-change turns. The narrated demo records this revision.
- Locked the revision and synthetic R1 manifest before examining any response. All 120 HTTP calls succeeded and all 24 mandatory handoffs were made. The first run scored only 41/216 pessimistically, 56/216 if five unsupported extra location claims count as misses. Individual plan membership rows supplied an incidental zone to a public plan. The test reveals an important boundary between public catalog facts and facts about specific customers. No membership identifier was in those replies. Count this set as exposed for subsequent changes.
- Correct the underlying classification. Treat individual memberships as records, and never as public links between places and plans. Keep login sessions private, admitting only a narrowly defined public hourly tariff schema. Use explicit units, bracket endpoints, active offers and nonoverlapping volume prices. Check the current plan attributes and charges without making a reservation. Hand off when an applicable rate is missing. Keep the prior blind result intact. Validate this change with independent mutation tests, exposed replays, and both public routes.

## Release verification and benchmark publication

- Published `b9fd2bc` after separating individual memberships from public plan locations and validating current fee units and quantity bands. Both practice shuffles scored 55/55. The public aggregate replay returned identical answers on one and six workers. Language earned 114/114 and all 29 determinate pairs. Each development business scored 27/27. The 24 local interpreter cases earned 42/42. The 1,560 previously exposed prompts outside R1 were unchanged in the fast diagnostic.
- Reviewed all R1 responses again with changed-answer checks. The exposed replay earned 154/216, split 44, 64 and 46. It had 65 supported answers, 24 required handoffs, 31 misses including 29 unnecessary handoffs, no observed penalties, no HTTP errors and 65/84 complete sessions. A correct booking status alone does not answer a question about a surcharge. The first attempt remains 41/216. No blind set remained for a new release estimate.
- The synthetic load schedule passed 1,100 checks over 660 sessions. The 600-turn trial with twelve workers across three sources had 53.2 ms local p95. The public rehearsal passed three concurrent connections, 15 initial checks, 45 development turns, 144 cross-source turns, 168 topic-switch turns, six delayed follow-ups and 12 separate route checks. Maximum observed chat time was 7.350 seconds. Three older conversations resumed after a deployment change. Retired the disposable test source after the recordings and replays.
- Verified 101 production files against the runtime package, then confirmed the same manifest in a clean anonymous clone. The release matched all ten filmed responses. The narrated demo records the earlier `f552353` revision. The public video page was accessible without credentials and the stored video hash matched the locally decoded recording.
- Reproduced the README instructions and reran the complete suite on the release implementation with the practice archive present. All 596 tests passed in one uninterrupted run in 767.97 seconds. This includes the new membership tests and the modules that had setup timeouts on the previous build. Checked the anonymous GitHub rendering, all relative links in the changed Markdown and the deployed runtime digest.
- Keep the [README](../README.md) under the organizer’s 300-word limit. The [report](../docs/10-benchmarks.md) separates scored runs, first attempts, reviewed replays and reliability checks. The [machine-readable record](../docs/benchmarks.json) contains aggregate results only. Documentation changes leave the runtime package unchanged. Unstop entry and entrant declarations are separate owner actions.
