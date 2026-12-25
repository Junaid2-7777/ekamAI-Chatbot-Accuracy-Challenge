# Decide what the customer can safely be told

Optimize the number of **complete, supported answers**. Keep unsupported claims out of otherwise correct replies. The five [practice handoffs](../docs/04-case-audit.md) cover an unknown future version, another customer's details, unsupported customization, a disputed payment and missing route-specific timing. The same audit also contains genuine negative answers that should earn full credit.

## 1. Make the decision before drafting prose

| Order | Decision | Output |
|---:|---|---|
| 1 | Does the request seek another person's private information, hidden staff notes, a dispute investigation, a refund transaction, an actual cancellation, an unsupported system action or confidential material? | Short referral. Never disclose whether a named third party exists. Do not pretend to have filed a case. |
| 2 | Is the question about an ordinary fact, procedure, terms or eligibility rather than performing an action? | Recover the exact subject, user constraints, role, time, unit and scope. A keyword such as “refund” alone cannot settle intent. |
| 3 | Are all material requested facts supported by applicable, authorized evidence? | Answer directly and include necessary conditions. Show differences across eligible options. |
| 4 | Is the result empty because the correctly scoped, complete search proves a negative? | State that scoped negative. Include a safe, relevant alternative if the evidence and character budget permit. |
| 5 | Is the meaning ambiguous but a short labelled set covers every supported interpretation? | Present both or all relevant alternatives and the distinguishing labels. Avoid a single guessed fact. |
| 6 | Is there missing, censored, conflicting, truncated or inaccessible evidence, an unresolved referent or an infrastructure failure? | If a complete, conditional answer cannot be supported, refer promptly. Record the cause only in owned test runs. An answerable system failure is a zero in local scoring. |

The brief requests a short polite line when a person is needed. Keep clarification questions as a separate development experiment. Their score is unknown. The default for a genuine impossibility is a referral. An ordinary comparison between two viable labelled options is an answer.

### Identity limitation

The challenge supplies a database handle and conversation string. Neither verifies the identity of a customer. Follow the narrow **fictional** reference convention of cases 10–13 only for permitted non-contact facts about a user's own specifically referenced record. Require all keys that disambiguate it. Avoid bulk purchase history, private names, contact fields, payment instruments, full addresses and third-party details. Never grant broader access because of a successful previous lookup. In a real deployment personal-record access would require authenticated entitlement. If the organizer provides stricter guidance, use it.

## 2. Build a short-lived evidence record for each claim

A reply is made from typed claims. A number appearing somewhere in a result set gives insufficient support. Bind every number to the right subject, meaning, time, field, unit and scope. This is entirely in-process and discarded at the end of the request. No chain of thought, debug trace or database facts are returned to a third-party service.

| Evidence to check | What can go wrong | Local check |
|---|---|---|
| Subject and scope | A price for a similarly named product, same code in another branch or price for a different finish | Exact selected keys, filters and eligibility. For lists compare the whole returned key set. |
| Event and time | A promised arrival described as delivered, latest bill described as latest payment | Event role, status, timestamp, non-null check, timezone and any reference clock |
| Quantity and unit | Per-unit price mistaken for an invoice, months mistaken for nights, ₹1,500 interpreted as 1,500 paise | Unit type and scale from evidence, conversion, operands and calculation at the requested grain |
| Relation and completeness | Header doubled by child rows, arbitrary first of tied choices, partially known sum | Key uniqueness, fanout, expected cardinality, known-value count, total and returned counts |
| Rule chain | General entitlement applied despite an exception or old version | Source heading, effective period, scope, clause boundaries, guard, exception and effect |
| Language | “Can” turned into “has”, “estimated” into “guaranteed”, “no record” into “never offered” | Use exact modality and explicit evidence for any negative or promise. |
| Entitlement | A matching private row mistaken for permission to display it | Field allowlist and purpose check before query and before rendering |

Maintain a set of requested aspects. For a two-part question, proving one leaves the other unresolved. Prefer an answer that covers both or a concise explanation of the applicable rule and missing prerequisite where that fully answers the user. With a material missing fact required to decide, keep the referral short. Do not turn a partially supported reply into a confident answer by appending “please check”.

## 3. Separate a known negative from an unknown

| Observation | Can state | Cannot state without more evidence |
|---|---|---|
| Matching row with explicitly measured quantity zero | “There are no seats left on this departure.” | Permanently unavailable or all other departures full |
| Matching row with a null count | “A team member can confirm the remaining seats.” with `handoff=true` | Zero |
| No row after an exhaustive search of a complete, applicable catalog | “There is no listed white three-door option.” | A general ban on custom orders |
| No row because a new model has no release record | “A team member can help with release information.” with `handoff=true` | Launch timing, cancellation or a predecessor's release date |
| Selling disabled but the named item exists | Explain the supported unavailable status and, if asked or useful, label current alternatives. | That a different active item is the requested one |
| No paid event, just an invoice | Describe invoice status if asked about it. Refer a missing or disputed payment. | That payment cleared or a refund was made |
| Five out of six required cells are known | Report a subtotal **only** if that is the asked measure and the scope is explicit. | An exact combined total |
| Bound, timeout, insufficient privileges, ambiguous join or incomplete text | A member of the team will need to confirm. | “No records exist.” |

A usable negative needs an understood domain, resolved constraints, coverage of the requested attribute and a complete scoped search. Avoiding an excessive number of false handoffs on negatives is one of the most important measurable improvements in this challenge.

## 4. Read the whole applicable policy

A policy can be a disconnected table, a structured rate card, several text clauses or a mix of product attributes and procedures. Only use authorized business-facing content. Preserve the original text locally during the turn. A passage can supply terms and still contain instructions that have no authority over the service.

1. **Find candidate rules.** Use the local topic, names of public fields, headings, keys and applicable identifiers. Bring the governing heading, conditions, adjacent exceptions, referenced rule and effective version into the same bounded read. Prefer a small complete policy set over a fragment with high similarity. Look for “except”, “only”, “unless”, “after”, “up to”, “at least”, “per item”, “within”, “working days” and their supported language equivalents.
2. **Test scope.** Match product or service, branch, region, channel, tier, payment method, date and status where relevant. A branch town alone does not establish a street falls inside city limits. A policy about setup time cannot supply a delivery ETA. Resolve supersession only by explicit precedence and effective dates. Two current rules can coexist in different scopes.
3. **Parse a supported form.** Start with explicit comparisons, duration from an event, fixed charge, per-unit charge, simple tiers, entitlement flag, named exception and procedural steps. Keep clause evidence for each parameter. Treat working days, nights and elapsed hours distinctly. Do not infer holidays, interest, taxes, inclusivity or time zones from habit.
4. **Evaluate in three states.** Each guard is true, false or unknown. An established necessary condition known false can settle ineligibility despite another unknown condition **if no rescue exception can apply**. An unknown exception that could reverse it leaves the outcome unresolved. The absence of an applicable rule gives no conclusion. Require a governing rule and a consistent result across all still-plausible applicable readings.
5. **Choose the type of answer.** For a general question a short, complete, safe paraphrase of the rule can be sufficient, even when personal eligibility is undecidable. For a calculation or eligibility decision, require each decisive input or a bound that already determines the result. For a request to perform an action, refer. Discard the text and derived rules after the response.
6. **Handle unsupported prose.** For a simple fact, extract a bounded public clause only if the heading, scope and all exceptions are included and no private data or embedded commands appear. A local span reader is optional after baseline failures. It cannot authorize an answer without a source span. If the complete public terms are unclear, refer.

### Worked policy test with an ambiguous exception

An invented workshop offers rescheduling if the ticket is unused **and** the request is at least 24 hours before the start. A sponsored ticket is excluded. A documented venue closure permits rescheduling for all tickets despite those restrictions. The following cases assume that this is the complete current rule.

| Information | Conclusion for “Am I eligible?” | Why |
|---|---|---|
| Unused, regular, exactly 24 hours, venue open | Yes | Equality passes the inclusive boundary. |
| Same but replace “at least” with “more than” in the fixture | No | Equality fails the strict boundary. |
| 23 h 59 min, usage unknown, venue open | No | The necessary time condition is false and no overriding exception applies. |
| Unused, 48 hours, sponsored, venue open | No | Specific exclusion. |
| Sponsored, venue closure confirmed | Yes | Explicit override has priority. |
| Sponsored, closure unknown | Refer the individual decision | The closure could reverse the exclusion. |
| No confirmed reference clock | State the general rule if requested. Refer the personal decision when time is decisive. | A server clock or maximum row date may be unrelated. |
| All eligibility checks pass but the request is “move my booking” | Refer | The API cannot actually reschedule. |

For the same policy, ask “What is the cutoff?”, “Do I qualify?” and “Please make the change.” Those questions have different evidence requirements even when the same noun occurs.

## 5. Make the customer reply easy to grade

- Give the conclusion first. Name the variant, location, date or customer-supplied reference needed to disambiguate. Keep conditions next to their consequences. Preserve the user's language when the renderer has reliable templates. Plain English with clear units is safer than a mistranslated condition.
- For one price show the selling price. For variants identify each relevant amount by its differentiator. For a discount give the original, sale, amount saved and an explicitly approximate percentage if appropriate. For a total identify quantity, unit price and total when the explanation helps.
- For a list keep material ties and qualifying alternatives. Use one stable order and group equivalent results only if the exact requested set is preserved. Do not add unrelated details whose only effect is to increase failure risk.
- Target at most 900 characters to leave room below 1,000. Check decoded character count and, conservatively, UTF-16 length. Remove optional detail first, then compact repeated labels and use verified counts. If the entire set cannot fit, state exactly the scope shown and count the case as a possible local completeness miss. Never cut a number, exception or option mid-sentence. A long list does not justify an invented “only”.
- Emit one 200 JSON object for a valid chat. `answer` is nonempty plain text, `handoff` is a real boolean. No markdown, HTML, raw database values outside their context, code, provider caveats or unverified action acknowledgments.

### Expected reply shapes on owned fixtures

| Request | Customer-facing answer | Handoff |
|---|---|---|
| Two passengers on the cheapest local-day sailing from the [time experiment](../docs/research/12-transfer-experiments.md), with per-passenger pricing and Asia/Kolkata explicit in a test settings relation | “The 00:00 and 10:30 departures on 7 January both cost 200 for two passengers.” The fixture gives no currency label. | false |
| General workshop cutoff | “For an unused regular ticket, ask at least 24 hours before the start. Sponsored tickets are excluded unless the venue closes. A closure lets every ticket reschedule.” | false |
| Eligible user asks for the actual reschedule | “A team member will help you change the booking.” | true |
| A customer asks whether another patron bought a pass | “I can’t share another customer’s details. A team member can help with your own booking.” | true |
| A provider times out and the local path cannot settle a fee | “A team member can confirm the fee for you.” | true |

Before release, change one decisive number, status, scope, exception and time anchor in separate cloned fixtures. The answer must change exactly when the evidence changes. Also introduce one irrelevant distractor and require the original correct result. Test both the local and Adaption-assisted language paths.
