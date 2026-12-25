# Reading an unfamiliar database

**Start with the answer's unit.** “How many bookings?”, “how many guests?” and “how many places left?” might mention the same event and require three different computations. Define what one result row and one reported number mean before choosing tables. This is where the [practice audit](../docs/03-practice-database.md), [local field experiment](../docs/research/14-local-schema-retrieval.md) and [SQL studies](../docs/research/01-schema-and-query.md) most strongly affect the design.

## 1. Discover structure without memorizing business data

Run catalog reads as the supplied user, in a small fixed number of round trips. Detect server capabilities first. Use stable catalog fields common to the supported versions, and test missing privileges. Never request owner permissions, install extensions, create views or modify the search database.

| Build a local record for | Required fields | Failure to avoid |
|---|---|---|
| Relation | Stable source-local identity, schema, exact quoted name, kind, partitions, authorized projections | Mistaking two same-named tables for one, querying both a parent and its partitions or exposing internal notes |
| Column | Declared and underlying type, nullability, exact name, position, compatible operations and structural role candidates | Treating a string identifier as an amount or a timestamp as a calendar date |
| Key | Ordered components, uniqueness, null behavior, validation, parent relation | Assuming every `id` or a partial unique index identifies one row in every scope |
| Edge | Referencing and referenced relation IDs, paired columns, multiplicity, status and origin of evidence | Matching every child component to every parent component or following a reversed business relationship |
| Candidate role | Lexical forms and plausible semantic roles derived from structure only, including competing interpretations | Persisting a sample value, policy, free-form comment or inferred customer profile |

Start with schema usage and object/column privileges. Exclude system namespaces, temporary objects, unauthorized columns and unsupported objects. Never infer a universal negative from a partial view. Use qualified names for reads and relation identity for edges. Scope every map by source.

Use `pg_constraint.contype`, `conrelid`, `confrelid`, `conkey` and `confkey`. Pair by ordinal, grouped under a single constraint OID. Exclude dropped attribute slots. Check visible unique keys and types independently. A restricted role in practice could see all eight relations and **zero** foreign keys in `information_schema.table_constraints`, while `pg_catalog.pg_constraint` exposed seven. Include a non-owner integration test, with a composite key whose referenced columns are in a different physical order.

When no key is declared, generate **hypotheses** from stem, type, uniqueness, common scope and relation role. Require a unique parent for the relevant key and evidence that child values correspond to it. Reject a many-to-many shortcut, two opaque columns with overlapping small integers, or conflicting parent roles. A bounded sample can disprove a candidate. It rarely proves a global invariant. If the requested answer depends on an unverified edge, narrow to a fully checked scope or withhold it.

## 2. Select complete routes to facts

Split snake case, spaces, camel case and acronyms for search while preserving original identifiers. Use a small source-independent dictionary of business roles assembled from general language. Keep the authorized structural graph intact on small schemas. For wider schemas, rank fields per role across tables, retain multiple candidates and restore intermediate relations. Search disconnected text rules separately.

| Role pair that can be confused | Evidence that separates them | Test change |
|---|---|---|
| Planned vs actual | Due, estimated and promised dates compete with received, paid, delivered or checked-in events. Check state and nulls. | Move a promised date earlier without changing actual status. |
| Entitlement vs usage | Plan limit, booked seats, checked-in guests and available slots have different units and row grain. | Increase the limit without changing current bookings. |
| Current price vs paid amount | Tariff, effective discount, historical unit amount, header total and remaining balance live at different grains. | Change only the current tariff. |
| Opening vs closing | Names, weekly closures, local times, exception dates and overnight intervals | Move closing earlier. Same opening time. |
| Location of request vs location of fulfillment | Origin, destination, home branch, depot and branch with inventory | Exchange two city fields while keeping the other side fixed. |
| Public policy vs private operational note | Approved public rule source, row visibility, scope, heading and linked exclusions | Add a conflicting staff-only note that cannot affect a customer reply. |

First choose the subject and requested measure. Form candidate paths joining both to every material condition. A valid path includes an entity, measure, required filters, target group key and any time or rule anchor. Restore a bridge even if it shares no words with the message. A short path via the same branch cannot prove a purchase. Prefer an explicit line-item edge for purchase contents.

**Ranking order to implement.** Reject prohibited objects and impossible type, scope or role combinations first. Preserve direct qualified matches and mandatory user constraints. Prefer declared keys and direct event fields with the right grain. Apply synonyms, optional local encoder scores and hop count to prioritize what remains. Do not let a high lexical score override a scope conflict. If the label is opaque, a short bounded local check can help disprove it. No model can infer a missing business definition with certainty.

The initial search budget is three candidates per uncertain role and up to two **complete** competing plans. This is a tunable compute limit. Retain high-priority exact matches even if outside the shortlist. On small schemas examine every compatible role before a definitive negative. For larger ones a cut search remains incomplete. Two top-three encoder views covered 29 of 32 invented targets yet agreed on twelve wrong first choices. Use them only if a measured improvement justifies the deployment cost.

**Apply limits per role after decomposing the question.** In a [controlled ranking of the 25 factual examples](../docs/research/15-practice-retrieval.md), three global field candidates missed the selected role twelve times. The policy-text probes ranked 42nd, 34th and 33rd. Keep a separate path to governing terms and settings. For availability, require a specific inventory or capacity role even if a price or size wins the initial search. If using a quantized encoder, verify that changing unrelated batch contents cannot change a customer's evidence selection.

## 3. Bind mentions before arithmetic

1. **Protect the literal.** Preserve codes, dimensions, decimal points, negation, versions, accents and original word order. Separate a request for four units from a four-person capacity. Parse an amount only after assigning its role. Use exact, parameterized comparison for identifiers. Never fuzzy-repair a private reference.
2. **Find exact candidates.** Probe only authorized, plausible public names or attributes relevant to the current request. Keep original spelling and a normalized comparison form. Test multiple roles for location, size, variant, grade or product. No query against private contacts for disambiguation.
3. **Try controlled expansion.** When an ordinary public noun has no exact match, try token aliases, bounded inflections, safe transliteration variants or edit distance over a small, request-local candidate set. Use an installed similarity operator only when available. Preserve meaningful digits, negation and boundaries. A near match with a changed version is a different product.
4. **Resolve scope.** Intersect compatible matches across roles and enforce key relationships. A city can contain several branches. A product can have several eligible sizes and prices. If one well-defined answer covers all remaining possibilities, state the common answer with its scope. Otherwise list a few labelled variants or refer a genuinely unresolved request.
5. **Check status before filtering.** For a specifically named item distinguish absent, inactive, ineligible and eligible-but-unavailable. When recommending or ranking, filter to currently eligible choices first. Do not accidentally advertise a discontinued listing or treat zero inventory as a missing policy.

Keep probes few and batched. Start with a maximum of six statements per turn, including probes and verification but excluding transaction control. Prefer joined, scoped projections over sequential lookups. Set byte and row caps for materialized results and separate aggregate coverage queries. A capped candidate list is evidence of uncertainty. Do not claim no items exist because the first page did not contain one. These are starting limits subject to profiling.

## 4. Compile typed operations into reads

One operation describes the requested fact even if several SQL statements support it. The following fictional, local record describes a total at an invoice-line grain. Names are internal authorized references resolved for the request. It is **never** a provider request.

```json
{
  "operation": "sum",
  "subject": "invoice",
  "scope": ["branch_reference", "invoice_reference"],
  "grain": "invoice_line",
  "measure": {"operator": "multiply", "inputs": ["historical_unit_price", "quantity"]},
  "unit": "source_currency",
  "conditions": ["selected_product_only"],
  "output": ["line_subtotal"],
  "checks": ["one_currency", "all_amounts_known", "one_copy_per_line"]
}
```

Resolve each role to an allowlisted relation and field before compilation. Use separate parameter arrays for values. Quote qualified identifiers with the driver. Generate only approved read expressions. Forbid raw SQL, free-form order clauses, casts to arbitrary types, unverified functions, locking operations and state changes. [Technical security notes](../docs/research/11-postgres-and-operations.md) contain the rationale.

| Question family | Query shape | Acceptance condition |
|---|---|---|
| Single fact or existence | Fully scoped equality, join only the required entities | Unique subject or explicit complete set. A recorded zero is a fact. |
| Filtered list or feature | All predicates including eligibility, sorted output and separate total | Preserve strict versus inclusive boundaries, exceptions, unit and complete list. |
| Cheapest or largest | Filter first, calculate the actual effective measure, find all rows tied at the extreme, then order for display | Rank on measure alone. Exclude unknown price from numeric comparison without silently claiming a global minimum. |
| Counts | Count the requested entity key at its correct grain or sum actual units | A line, order, guest and ticket are different. Distinct price is never an entity count. |
| Order subtotal | Historical line amount times quantity, grouped by requested key before independent event joins | Compare to header only if both cover the same taxes, fees, discounts, status and item scope. |
| Header total for orders containing X | Filter parent keys by existence of a relevant line and sum headers once | Adding a second matching line to the same order leaves that header contribution unchanged. |
| Remaining capacity | Direct stock when defined, otherwise authorized capacity minus applicable reservations after grouping | All terms share event, timestamp, unit and scope. Recognize holds and cancellations if explicitly modeled. Never clamp impossible results. |
| Latest event | Filter to accepted event type and non-null event time, then order by that time with explicit tie behavior | Match “last payment”, “next renewal” and “last invoice” to different event types. |
| Policy or schedule | Retrieve relevant heading, full clause bundle, version, scope and exceptions using bounded reads | Check effective date, thresholds, closures and applicability before any customer-specific conclusion. |

Use decimal operations for money and clear conversion evidence for paise, cents, currency and percentages. Avoid floating-point comparisons at monetary boundaries. Return a labelled approximation only where warranted by the evidence. Missing currency may justify a literal stored amount with explicit uncertainty if the unit is genuinely irrelevant. Never silently assume INR or convert a unitless amount.

## 5. Test competing explanations

Choose a cheap check that would change if the proposed path were wrong. Test it within the same snapshot. For joins, compare the number of unique subject keys before and after expansion. For a total, compare parent scope and grouped child scope. For a minimum, ask whether another eligible row has a lower amount or ties it. For a negative, first establish the search domain, interpret the filters and verify independent prerequisites. A missing configuration join can hide an entire timetable. In the [separate-reader test](../docs/research/12-transfer-experiments.md), removing the pricing and time-zone settings returned zero rows while all six departures still existed. Test an absent requested variant against its complete parent set, without requiring the variant itself to exist.

A second path may be more informative than a second model vote. Test a second path only to resolve a concrete ambiguity and only if time remains. A model-majority vote or an identical number cannot overrule an incompatible unit, time anchor or subject. If two plausible paths still disagree and no rule chooses between them, stop. Query timeout, truncated evidence and the absence of an attribute are never proof of a negative.

## 6. Minimum acceptance set before adding a learned ranker

- Two schemas with the same relation names, different meanings and overlapping codes remain isolated.
- An unseen schema with mixed-case names, a composite edge, undeclared relationship and an unconnected policy table works where evidence permits. Unrecoverable edges cause no invented facts.
- A new field with a very similar name and wrong role cannot change the outcome of a previously exact question.
- Recreate the [four SQL experiments](../docs/research/12-transfer-experiments.md) as committed ordinary tables in an owned test database. The original temporary tables are invisible to other sessions. Expose necessary business semantics, including unit, timezone and billing rules, as authorized test data. Then remove those settings to check unsupported inferences. Check both changed and unchanged answers after each mutation.
- Reordering columns or rows leaves ties and totals unchanged. A change in actual shipment, price, eligible flag or rule changes just the relevant claims.
- The runtime contains no business-specific overrides, known practice products, typed answers or hidden lookups of repository documents.
