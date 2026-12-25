# Patent landscape for the Ekam support API

**Start with three checks.** Verify what one joined row represents, which constraints a follow-up changed, and whether the database can support each sentence in the answer. Each check catches a different kind of plausible but wrong reply. They can be tested without a hidden database, a model fine-tune or an additional hosted service.

The [claim and family register](05-patent-families.md) covers 29 publications grouped under 28 family IDs. The comparisons below translate that evidence into original experiments. They are engineering recommendations. The [kickoff contract](../02-contract.md) and [organizer rules](../01-event.md) remain authoritative. A published claim supplies no accuracy estimate on this task.

## 1. Two answers can be numerically plausible for different reasons

Consider a customer asking for the total paid on orders containing a particular product. A search for relevant tables could recover the customer, order, item and product relations correctly. A valid join could still multiply the order total. Even a check that every quoted rupee amount occurs in some source row would miss a wrong aggregate.

Three separate questions matter.

| Question | What the records contribute | What to test locally |
|---|---|---|
| Which relationship represents the request? | [Google’s join-path grant in China, claim 1](https://patents.google.com/patent/CN107016011B/en) ties alternative interpretations to paths. [Oracle’s query graphs, claim 1](https://patents.google.com/patent/US11816102B2/en) distinguish entities from relationships. | Construct a source in which an item is stocked at a branch but absent from a purchase. A question about the purchase must follow purchase lines. Merely reaching the same product table is insufficient. |
| What is the unit being counted or summed? | [Snowflake, grant claim 1](https://patents.google.com/patent/US12801599B2/en) examines relationship direction in generated SQL to catch repeated contributions. | Declare the target as a booking, transaction line, unit or customer before aggregation. Reject plans that can duplicate the target without an explicit reduction to the intended key. |
| Does the numerical statement follow from these rows? | [Cornell, international application claim 1](https://patents.google.com/patent/WO2019090318A1/en) tests text statements against relational queries. [IBM, grant claim 1](https://patents.google.com/patent/US12769726B2/en) uses artificial data to compare SQL results with a second result. | On invented fixtures, use hand-computed answers. Exact keys, multiplicity and units matter. On live data, compute from the validated plan locally and render the measured answer directly. |

The [practice audit](../03-practice-database.md) found ₹180,218,539 in order headers, ₹388,019,323 after repeating headers for every line, and ₹144,198,518 after treating equal amounts as duplicates. All three calculations execute successfully. This is the strongest local reason to check aggregation before spending the remaining latency on another generation pass.

### A small independent test that separates five mistakes

Use a fictitious reservations business. The amounts are recorded in rupees. Each booking has a unique reference and one total. Prices below are extended line amounts. Payment is settled in full, with no tax, discount or fees.

| Booking | Total | Lines |
|---|---:|---|
| B1 | 120 | Workshop 45, workshop 35, lunch 40 |
| B2 | 120 | Workshop 70, lunch 50 |
| B3 | 80 | Lunch 80 |

- The total on bookings containing a workshop is **240**. Summing headers after filtering joined workshop lines yields **360**. Deduplicating monetary values yields **120**. Summing all booking totals regardless of product yields **320**.
- The spend on the workshops themselves is **150**. There are **three** workshop lines and **two** bookings containing a workshop.
- A result containing B1, B2 and B3 contains every expected booking for the workshop filter but is wrong. Compare both missing and extra keys.

**Control experiment run on 25 December.** In-memory SQLite reproduced the arithmetic below using synthetic records only. A semijoin counted each matching booking once. Two deliberately wrong controls summed repeated booking totals and distinct amounts. The renamed copy used integer keys and reversed insertion order. The price change was applied after splitting the line.

| Test | Matching booking total | Workshop spend | Workshop lines | Repeated header sum | Distinct amount sum |
|---|---:|---:|---:|---:|---:|
| Original | 240 | 150 | 3 | 360 | 120 |
| Renamed tables and columns, integer keys | 240 | 150 | 3 | 360 | 120 |
| Split B1’s 45 into 20 and 25 | 240 | 150 | 4 | 480 | 120 |
| Add 10 to B2’s workshop and total | 250 | 160 | 4 | 490 | 250 |

The last row makes a faulty distinct-amount query look correct. This is why both same-total bookings and a price mutation belong in the test suite. These checks establish expected outputs for a later PostgreSQL service test.

## 2. Schema matching has several points of failure

A role limited to SELECT may see no foreign keys in some information-schema views. The [restricted-role reproduction](../03-practice-database.md) found all seven declared relationships in PostgreSQL’s catalog. [Oracle’s composite-key discovery grant](https://patents.google.com/patent/US12287774B1/en) explores candidate pairs when declarations are absent. For this challenge, a missing relationship in a particular view should first trigger a check of authorized metadata. A guess based on overlapping IDs should be labelled uncertain. Do not build a persistent copy of scoring values.

| Alternative | Working assumption | Decision for the build |
|---|---|---|
| [Rule-based matching, IBM claims 1–2](https://patents.google.com/patent/US12670218B2/en) | Local names or values resemble the customer’s wording. | Measure exact and fuzzy candidate recall on invented schemas. Protect IDs, versions, negations and numbers from aggressive spelling correction. |
| [Extractive linking, IBM claims 1–3](https://patents.google.com/patent/US20260154260A1/en) | A decoder’s internal representations are available to a trained candidate scorer. | Use identifier recall as a development diagnostic. Do not make undocumented provider internals a dependency. |
| [Learning from subsets, Oracle claims 1–5](https://patents.google.com/patent/US12657169B2/en) | Training examples include correct SQL identifiers and schema subsets. | Add neighboring keys to a table shortlist locally. Compare the shortlist with a full authorized catalog on small synthetic sources. A short context is a loss if it drops the linking table. |
| [Controlled vocabulary, Unscrambl claims 1–5](https://patents.google.com/patent/US11604790B2/en) and [intermediate form, Oracle claim 1](https://patents.google.com/patent/US20240061832A1/en) | A structured interpretation can be inspected before execution. | Ask for an operation, relevant spans, comparisons and requested output. Locally check each against the current source. A well-formed operation can still refer to the wrong field. |

**Two independent diagnostics.** On synthetic sources, check whether the candidate set contains every necessary relation and column, including tables that the user never names. Separately check whether the selected query returns the right result when the required candidates are supplied. The first failure calls for broader discovery. The second points toward ambiguous bindings, joins or query semantics. For sources with several equivalent plans, accept any complete valid path.

## 3. Conversations require edits, protected literals and a clock

[ThoughtSpot’s conversational analysis, claims 2–4](https://patents.google.com/patent/US11580147B2/en) distinguishes a fresh question from a transformation of an earlier request. [Intuit’s clarification design, claim 1](https://patents.google.com/patent/US12412031B2/en) explicitly anticipates a user reply when confidence is low. Ekam’s ordered sessions do not promise that the next scripted message will supply a clarification. Prefer a short complete list of supported alternatives when safe and unambiguous. If a required fact cannot be determined, follow the handoff rule.

| Synthetic turn | Expected operation | Common wrong shortcut |
|---|---|---|
| “Central mein 6 pm ka workshop available hai?” | Bind branch, time and activity. | Interpret 6 as party size. |
| “Aur 7 baje?” | Replace only the time. Carry the evening interpretation when supported by context. | Add a second time predicate or drop the branch. |
| “Kisi aur branch mein?” | Release the branch constraint and use the last requested time. Exclude the previous branch from the alternatives. | Search every time or keep the old branch restriction. |
| “Can I cancel my booking B2?” | Start a new booking-policy request. Use only the reference and relevant policy. | Treat the previous workshop details as constraints or claim to have cancelled it. |
| “Actually refund it now.” | Recognize the requested action and refer. | Give policy text alone or promise payment. |
| “What time do you open?” | Reassess the new informational request. If branch-specific hours differ, name the relevant options when compact. | Make every later turn a referral or silently revive an unrelated branch. |

These invented messages test conversation state. For each follow-up write an independent full question and compare results with the conversation. Interleave another source using the same session label. An interpretation from one business must never affect the other.

- **Language.** [Flipkart’s application, claims 1–3](https://patents.google.com/patent/US20230126030A1/en) focuses on mixed-language translation and spelling variation. [US Technology International’s grant, claim 1](https://patents.google.com/patent/US12437163B2/en) separates translation from intent detection. Compare English, Romanized Hindi, Devanagari and mixed-script paraphrases of the same synthetic request. Keep names, codes and numeric units stable. A change from “is a refund available?” to “refund it” should change the action even if the rest translates identically.
- **Time.** [The competing-date-column application](https://patents.google.com/patent/US20250095635A1/en) and [the time-operator application](https://patents.google.com/patent/US20250225342A1/en) concern different errors. A return rule may require the actual delivery date rather than the promised date. Even on the right column, a timestamp equality test will miss most of a day. Test the day before, boundary day and day after with an explicit reference date. If the reference clock is unclear, communicate the supported date or condition and avoid an invented deadline.

## 4. A correct answer needs permission, support and completeness

[Oracle’s PCT application, claim 1](https://patents.google.com/patent/WO2026043626A1/en) considers an authenticated client whose application-level rights differ from a database session. [Toronto Dominion Bank’s application, claims 1–3](https://patents.google.com/patent/US20260044621A1/en) considers requester-specific result filtering. The scorer gives the bot a connection and a conversation label. Neither establishes a customer’s identity. The [practice cases](../04-case-audit.md) expect narrow fictional order lookups and refuse third-party details. Do not generalize the fixture into a production authorization policy.

**Boundary for Adaption Labs.** As a conservative reading of B3, keep credentials, schema and metadata, database values, query results, policies and previous factual replies out of hosted-model requests. Use only a minimized, locally sanitized interpretation task when appropriate. Resolve the operation against the database inside the service. Never rely on a later redaction of model output to protect an earlier export. The organizer would need to clarify any broader permission.

**Check each statement before sending.** [Quantiphi, claim 1](https://patents.google.com/patent/US12204524B1/en) associates statements with factual references before shortening the answer. [Microsoft, claims 1, 5 and 6](https://patents.google.com/patent/US20260094025A1/en) separates support, relevance and omissions. For this API, the checks can often be simple.

1. For a count, verify the set being counted and its unit. For a price, bind the currency, date, variant and price type. For a policy, bind its conditions and exceptions.
2. Compare the answer with the question’s requested set. An answer with two valid choices can still be wrong if five were requested and available. If the 1,000-character limit prevents a full list, explicitly scope a useful subset and avoid claiming completeness.
3. For changed conditions, apply a documented effective interval when available. A record’s creation date alone does not establish its applicability. [Amazon’s time-aware evidence check](https://patents.google.com/patent/US12353469B1/en) and [Constructor’s conflict-handling grant](https://patents.google.com/patent/US12809897B2/en) both motivate tests with competing statements. B3 rules out writing a corrected knowledge base. Refer if equally applicable rules disagree.
4. Render the verified result in plain language. Keep checks local and transient during scoring. Display debugging traces only against invented or practice data outside the scoring service.

## 5. Handoff is a separate decision

[IBM’s no-answer candidate, claim 1](https://patents.google.com/patent/US9740769B2/en) is a useful counterweight to systems that must always pick the nearest match. [Confidence-based transfer](https://patents.google.com/patent/US10574824B2/en) and [sentiment-triggered transfer](https://patents.google.com/patent/US12231380B1/en) solve different customer-service problems. For Ekam, first check whether the request requires a person, then whether the evidence is adequate. Neither sentiment nor a raw model confidence value determines that.

| Input evidence | Decision for the contest | Test pair |
|---|---|---|
| A complete inventory slice and an explicit zero | Answer the scoped negative. | Keep product and branch fixed, change quantity from one to zero. |
| A missing inventory observation with no completeness guarantee | No basis to assert zero. Refer if availability cannot be established elsewhere. | Remove the observation entirely. |
| A valid purchase and a clear rule | Explain eligibility, including the condition. | Change the status across the policy boundary. |
| The same purchase with a demand for an action | Refer without claiming an action. | Change request wording only. |
| Payment dispute, personal contact details or unauthorized disclosure | Refer even if the record is present. | Repeat politely and angrily. The decision should be stable. |
| A failed lookup or contradictory sources | Avoid unsupported facts. Count the technical failure separately in development. | Simulate an unavailable relation or two equally applicable incompatible policies. |

[Oracle’s calibration grant, claim 1](https://patents.google.com/patent/US12430330B2/en) predicts the correctness of a logical form from decoder beam scores. Competition scoring depends on the entire reply. Evaluate the final action and each fact on held-out local data. The exact tradeoff is available from the [scoring weights](../02-contract.md). Replacing a fabrication with a correct answer recovers five points. An unjustified referral on a solvable question sacrifices two.

## 6. What to measure before adopting a technique

Use [schema and wording perturbations](https://patents.google.com/patent/US20260162009A1/en) and [standalone equivalents for follow-ups](https://patents.google.com/patent/US20260300283A1/en) as evaluation designs. Do not create training records from the scoring stream.

| Comparison on the same synthetic turns | Primary measurement | Regression to reject |
|---|---|---|
| Relationship selection with and without an explicit target unit | Correct aggregate, distinct key set and multiplicity | Correct syntax paired with extra entities or multiplied totals |
| Exact names versus bounded fuzzy matches | Added supported answers minus new unsupported answers, weighted by score | Version numbers, IDs, negative words or quantities change |
| Context-free versus explicit follow-up edits | Agreement with the independently written full request | Carryover after topic reset or across a source boundary |
| A single lookup versus checking coverage before answering “none” | Correct negative rate and correct referral rate, separately | Missing observations presented as zero |
| Free-form rendering versus local formatting of typed facts | Unsupported clauses per reply and complete-answer rate | Added fees, promises, contacts or missing required options |

Report scores per business, counts of failures and latency, including timeouts. Keep variants of one scenario in the same split. A dozen paraphrases of a single order provide little evidence about a new schema. No comparison above has been run against a submitted bot.

## Search scope and limits

The 25 December search used public Google Patents records and their family, citation and related-application tables. Queries covered undeclared composite keys, join-path ambiguity, extractive and fuzzy schema linking, controlled language, conversation edits, code-mixed intent, date operators, access controls, double counting, relational fact checking, unsupported answers, human transfer, mock-data validation and multi-turn augmentation. Publication details were checked against the record headers and cited claim text. See the [register](05-patent-families.md) for the repeatable lookup method and the distinction between applications and grants.

Searches for the host names Ekam Internet LLP, EkamApps and ComWise in this index did not identify a relevant filing attributable to the organizer. Alternative names, unpublished applications, coverage gaps and non-English terminology limit that finding. The selection favors English-language records with visible claims, includes an English rendering of a Chinese publication, and traces two Indian priority filings. The review covers technical disclosures only. It does not establish worldwide clearance.
