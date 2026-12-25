# From a customer's words to a defensible query

**Research review · 25 December 2026.** The strongest first experiment is to let a model interpret what the customer wants, then bind that request to the live database locally. Keep the full authorized relation graph available locally. Rank likely fields for each request, check competing joins and calculate the answer at the requested level of detail. Test whether additional generation improves points after accounting for timeouts and unsupported claims.

The [competition contract](../02-contract.md) allows 60 seconds to connect and 30 seconds per reply. It forbids storing, logging or exporting scoring data. The [practice audit](../03-practice-database.md) found that a SELECT-only role saw eight tables but no foreign keys through two common information-schema views. All seven keys were recoverable through the PostgreSQL catalog. These constraints change which parts of published methods can be useful.

The results below come from the linked papers. **EX** means execution accuracy against a benchmark's reference results. Exact match compares representations of SQL. Neither directly measures the event's plain-text answers, policies, handoffs or time limits. Figures are within-study observations. Links to arXiv may refer to preprints or author versions of published papers. The proposed checks are original experiments for this event.

**Scope and method.** Searches of ACL Anthology, arXiv and full-text scholarly results covered schema linking, value grounding, join selection, execution-guided decoding, confidence, conversational SQL, Hinglish, missing evidence, factuality and robustness. The [conversation](02-conversation-and-abstention.md) and [evaluation](03-evaluation-and-robustness.md) reviews cover the latter topics. We used primary paper records to establish scope and inspected methods or result tables where experimental conditions mattered. This is a targeted review of transferable ideas, including conflicting and negative results. We did not reproduce the authors' model runs.

## 1. Separate three questions about the schema

| Question | Research evidence | Local design implication |
|---|---|---|
| Which operation does the customer want? | [RESDSQL, AAAI 2023](https://arxiv.org/abs/2302.05965) orders candidate schema items and decouples the SQL skeleton from its concrete references. The authors evaluate on Spider and three robustness variants. | Identify the operation, requested unit, comparison direction and grouping independently of names. A total number of reservations and a total number of guests use the same relations but different measures. |
| How do the relevant relations fit together? | [RAT-SQL, ACL 2020](https://aclanthology.org/2020.acl-main.677/) jointly encodes schema relationships and question links. It reports Spider exact match of 57.2%, rising to 65.6% with BERT. | Represent keys, membership, edge direction, column roles and question spans separately. A table name alone cannot establish which side of a one-to-many edge owns an amount. |
| Where does a phrase actually occur? | [BRIDGE, Findings of EMNLP 2020](https://aclanthology.org/2020.findings-emnlp.438/) augments selected fields with cell values mentioned by the user. [BIRD, 2023](https://arxiv.org/abs/2305.03111) spans 12,751 examples over 95 databases in 37 domains and emphasizes messy values, outside knowledge and efficiency. | Use small, targeted, transient lookups against permitted attributes. A district embedded in a branch label may be a better match than the city field. External knowledge in a benchmark gives no permission to invent a business rule here. |

**Concrete test.** An invented rental business has categories, vehicles, depots and hire contracts. A customer asks how many compact cars can be collected at a depot on Friday. The word “compact” might occur in a category table, the depot in another, and bookings in a third. A count of vehicles assigned to the depot is insufficient if a reservation interval overlaps Friday. If no availability or booking information exists, distinguish fleet size from availability. A model that substitutes one for the other can return a plausible, fully executable number.

### What to inspect first

1. Identify the authorized application relations and columns. Resolve namespaces, case-sensitive identifiers, data types, nullability, key order, relationships and uniqueness. Distinguish declared constraints, inferred associations and unknowns. Select using the actual contest privilege level.
2. Label likely roles locally from identifiers, type compatibility and graph position. Treat them as hypotheses. A column called `amount` could be a unit fee, invoice total, payment or refund. Its parent key, date, units and relationship to line items matter.
3. Resolve untrusted user spans against plausible fields with a bounded exact lookup before fuzzy matching. Protect identifiers, version numbers, units and quantities from destructive spelling correction. Match names and labels only where permitted. Several equally good matches require named alternatives or a safe referral.
4. Check the requested operation against the available evidence. An independent policy relation may be essential even if no foreign key reaches it. Keep the absence of a field separate from a matching row whose value is zero, null or explicitly false.

## 2. How much of the schema should survive retrieval?

Published results point in different directions. Their conditions explain much of the difference.

| Study and conditions | Finding | Consequence for this sprint |
|---|---|---|
| [The Death of Schema Linking?, 2024, section 4 and Table 2](https://arxiv.org/html/2408.07702v2) | With schemas that fit the context window, the authors sampled 10% from each BIRD development database. Gemini 1.5 Pro scored 60.54 EX in the full pipeline and 55.78 with table-then-column filtering. Their experiments also show weaker models can benefit from filtering. | Measure lost required columns before attributing any gain to shorter context. An omitted unit, predicate or bridge can make an otherwise easy question impossible. |
| [Rethinking Schema Linking, EACL Findings 2026, Tables 1–2 and 5](https://arxiv.org/html/2510.14296) | Combining table-first and column-first retrieval on BIRD development raised GPT-4o-mini zero-shot EX from 45.70 with all fields to 51.11 with retrieved fields. The oracle scored 56.84. The same study measured a 52.09 to 57.86 change with Gemini 2.0 Flash. | Run two local passes. A useful column can recover a weakly named table. A strongly matching table can rescue an opaque column. Compare their union with one-way selection on the same cases. |
| [CHESS, section 4.2.2 and Figure 3](https://arxiv.org/html/2405.16755) | The authors merged BIRD databases to simulate up to 4,337 columns. With Gemini 1.5 Pro, schema selection at the largest size raised Pass@1 to 61% and Pass@5 to 63%. The reported token advantage compares different sampling budgets. | Preserve a compact full graph and narrow individual operations. Recreate a large-schema condition by adding unrelated tables locally. The 52-column practice schema cannot establish the crossover point. |
| [CORE-T, EMNLP 2026](https://arxiv.org/abs/2601.13111) | In a pooled collection without database identifiers, retrieval followed by coherent subset selection and compatible-table recovery improved table-selection F1 by up to 22.7 points over dense retrieval. | Recover a weakly matched bridge within the correct source. Its open-book search setup differs from the event, which provides a source identifier. Never pool tenants or cache their row content. |
| [Calibrated Bayesian Selection of Schema Subgraphs, 2026 preprint](https://arxiv.org/abs/2609.20294) | Under a fixed budget the foreign-key graph helped retain complete table sets. When the system chose the set size, a learned prior on size explained the improvement in this study. | Compare fixed top-k with a variable-size set and measure recovery of every needed element. A universal table cutoff cannot be inferred from a single business. |

The experiments above concern information available to their own models. Here, “full schema” means the **local** resolver can inspect all authorized metadata. Sending the full schema or even a reduced schema to a hosted model would need separate clearance under the scoring-data restriction.

### A better diagnostic than average column recall

For each synthetic reference question, list one or more acceptable combinations of relations, keys, fields and predicates. Mark retrieval successful if **at least one complete combination** is present. Measure this before generation.

For example, retaining nine of ten fields can produce 90% column recall yet fail every turn if the missing field distinguishes cancelled bookings. Conversely, a view may support an equally valid query without matching the base-table reference. Review legitimate alternate plans. Log failures by missing bridge, omitted status, wrong time field, value collision or unavailable evidence on locally owned test data only.

## 3. Correct joins depend on the question's unit

[SchemaGraphSQL, 2025](https://arxiv.org/abs/2505.18363) starts from inferred endpoint tables, follows foreign-key paths and post-processes the resulting schema. [APEX-SQL, KDD 2026](https://arxiv.org/abs/2602.16720) combines hypotheses about column roles with profiling and graph connectivity. It reports 70.65% execution accuracy on BIRD and 51.01% on Spider 2.0-Snow. The latter includes a different engine and task mix. The useful idea is to test a role hypothesis against evidence before committing to the path.

**Counterexample to shortest-path selection.** Imagine a booking linked directly to its sales office and indirectly through a trip to a departure terminal. A customer asks where the coach leaves. Both are locations. Following the shortest route to a location can yield the office instead of the terminal. A useful resolver carries edge roles such as “sold by” and “departs from” and rejects paths that answer a different question.

| Intent in an invented transport database | Defensible operation | Mutation that exposes a weak query |
|---|---|---|
| Total paid for trips including a given stop | Establish qualifying trip IDs once, then aggregate settled payment records at their own key | Repeat the stop on one itinerary. The amount should remain unchanged. |
| Number of travellers | Sum the applicable headcount or count unique passenger identities, according to the wording and schema | Put two people on one reservation and the same traveller on two days. The expected measures diverge. |
| Price charged when booked | Read the transaction's historical amount in the recorded currency | Change today's tariff. The previous receipt stays fixed. |
| Earliest available departure | Filter applicable date, direction, service state and capacity first, then handle ties | Add a sold-out earlier departure and two equally early valid ones. |
| Exact remaining seats | Resolve capacity, taken seats, status exclusions and the appropriate trip instance | Give a route two departures. One is full and the other has seats. A route-level count answers the wrong question. |

Before accepting a path, identify the row that owns each measure, which joins may duplicate it, and whether filtering can be expressed as existence. When an inferred edge is unavoidable, test whether the proposed parent key is unique and whether a bounded check finds unmatched children. A successful sample alone does not prove a relationship. The [practice arithmetic experiment](../03-practice-database.md) demonstrates both accidental multiplication and the failure of deduplicating amounts.

## 4. Constrain the work and use feedback selectively

- [PICARD, EMNLP 2021](https://aclanthology.org/2021.emnlp-main.779/) filters inadmissible next tokens through an incremental parser during decoding. A remote endpoint may not expose token control. A practical substitute is a narrowly typed request representation validated by local code. Compile only supported read operations from approved data types, joins, comparisons and aggregations. Structured output by itself does not establish the right interpretation.
- [Execution-guided decoding, 2018](https://arxiv.org/abs/1807.03100) rejects faulty partial programs using execution evidence. Its experiments included WikiSQL, ATIS and GeoQuery. A PostgreSQL service can test a finished, validated query within a bounded read-only transaction. Successful execution only confirms that the engine accepted the operation.
- [DIN-SQL, NeurIPS 2023](https://arxiv.org/html/2304.11015) decomposes schema linking, problem classification, generation and correction. The authors reported 85.3% Spider test EX and 55.9% BIRD test EX, with roughly 60 seconds per Spider question in their GPT-4 setup. That measured time exceeds the entire chat allowance here. Use decomposition as separate testable functions and keep the remote call count low.
- [Are These Modules Worth Their Cost?, 2026 preprint, sections 3–5](https://arxiv.org/html/2608.28432) compares 17 configurations on four main backbones across 1,534 BIRD development items. A repair triggered by execution errors or empty results gained 1.83–4.89 EX percentage points in their experiments. Since Ekam awards supported negatives, verify the original predicates before any retry and never silently relax a customer's filters just to get a row.
- [SIRIUS-SQL, 2026 preprint](https://arxiv.org/abs/2606.01246) treats execution errors, timeouts and empty sets separately and combines different selection signals. Apply the distinction locally even if a multi-model system cannot fit the deadline.

| Observation after a permitted query | Next check | Avoid |
|---|---|---|
| Unknown identifier or incompatible type | Re-resolve the binding once against metadata, if time permits | Passing a raw exception to the provider |
| No rows | Confirm entity identity, units, aliases, scope, reference completeness and exact constraints | Concluding that the service never exists or silently substituting a different item |
| Row present, zero value | Check that the field really measures the requested property | Treating zero as missing |
| Null value, unavailable field or conflicting policies | Look for directly applicable evidence, otherwise refer | Replacing an unknown with zero or a typical industry value |
| Valid nonempty result | Check the original question, key multiplicity, completeness and time reference | Treating the first successful execution as a correctness certificate |
| Timeout | Preserve time for a valid response and count the failure in rehearsal | Repeating the same heavy query until the HTTP deadline expires |

## 5. Candidate selection, latency and cost

[SQLPrompt, 2023](https://arxiv.org/abs/2311.02883) selects frequently repeated execution outcomes from diverse prompts or models. [SQL-PaLM](https://arxiv.org/abs/2306.00739) combines error filtering with consistency and execution-based selection. [XiYan-SQL](https://arxiv.org/abs/2507.04701) goes further with different generation styles, schema candidates and a trained selector. These studies explain why multiple proposals can help when the first interpretation is weak. They also depend on contexts, models or training that the event does not supply.

**A possible local decision rule.** Produce a second interpretation only for a specific unresolved question such as “current tariff or historical fee?” Compare the implied unit, path, clauses, role of each named entity and completeness. If agreement is caused by all example prices being the same, give the vote little weight. Where two plans diverge, prefer one supported by an unambiguous user constraint or published rule. A tie in evidence should not generate an invented fact. See [selective prediction](02-conversation-and-abstention.md).

[DPC, 2026 preprint](https://arxiv.org/abs/2604.15163) constructs small distinguishing databases to separate candidates that otherwise appear equivalent and cross-checks SQL against a second computational approach. Use that insight **offline** on invented data. In the transport example, assign one ticket two stops, one receipt and a changed current fare. A hand-worked expected value can now distinguish three executable but incompatible plans. Never create test tables in a scoring database.

[EllieSQL, 2025](https://arxiv.org/abs/2503.22402) reports over 40% fewer tokens on BIRD development without a performance loss relative to the most expensive strategy in its study, using a learned router. [Beam Search, Self-Consistency, and the Limits of Inference-Time Scaling, 2026 preprint](https://arxiv.org/abs/2608.25761) found stronger models often beat more samples of smaller ones with grammar-constrained, four-bit Qwen2.5-Instruct on 1,034 Spider development examples. Neither result establishes the fastest or strongest Adaption Labs deployment. Test one short interpretation against one conditional retry before adding any wider search.

Run comparisons at equal **end-to-end** budgets. Report completed turns, points, erroneous added facts, p50/p95 latency, slowest request, provider calls and token use. Time database work, model waiting and local validation independently on synthetic inputs. A low average can coexist with timeouts when three sources and several sessions run at once. An apparent gain from a slower strategy should survive including all late turns as zeroes.

## 6. What can be sent to Adaption Labs?

[MaskSQL, 2025, sections 5–6](https://arxiv.org/html/2509.23459v2) studies replacing sensitive schema and question elements with abstract symbols before remote reasoning. Table 1 reports 55.66% EX under its fuller privacy policy and 62.66% under a more permissive policy on a 300-query BIRD development subset. Direct GPT-4.1 prompting in its untrusted setting reached 75.66%. The authors evaluate masking recall and resistance to re-identification separately. An experimental privacy trade-off cannot grant permission to transmit scoring data.

A conservative architecture for the [unresolved export question](../01-event.md) would use **only a fixed, database-independent vocabulary and minimized user intent** at the hosted boundary.

| Local operation | Remote role, if used | Data kept out of remote requests |
|---|---|---|
| Classify sensitive requests and replace customer-specific spans with fresh local placeholders | Interpret a sanitized, context-limited request, for example choosing between count, fee and availability | Credentials, source/session handles, private identifiers, raw sensitive turns and previous factual answers |
| Bind the interpretation to the specific database | None | Schema, metadata-derived summaries, aliases that reveal the graph, queries, result cells and policy text |
| Execute, validate, calculate and render | None | Error details, counts, dates, prices, excerpts and derived facts |

The safety of any masking step needs separate validation. If a turn cannot be minimized reliably, process it locally or refer it. A useful test fixes an identical sanitized user intent, swaps the underlying schema and rows, and captures the outbound request using a **local mock on synthetic fixtures**. Apart from unrelated transport metadata, the semantic payload must be invariant. Include corrections, follow-ups and error paths. Check that no placeholder mapping leaves the service and that errors or telemetry never forward context. No analytical record of scoring data should persist.

## 7. Smallest informative comparison

Use the same new synthetic businesses and user turns across variants. Change one component at a time.

| Variant | Change | Failure to measure before promotion |
|---|---|---|
| A | All authorized metadata available locally, one interpretation, explicit joins | Unresolved entities, invalid plans, unsupported claims and overall score |
| B | Rank from both table and column directions, then recover bridge tables and disconnected policy candidates | Required-set losses and wrong role choices, especially on small schemas |
| C | Add a targeted value probe for the least certain non-sensitive binding | False fuzzy matches, lost version numbers and added tail latency |
| D | Add one bounded alternative plan or repair on a diagnosed failure | Cases rescued versus correct negatives destroyed, new fabrications and timeouts |
| E | Add explicit checks for unit, grouping, duplicate paths, scope and policy prerequisites | Reduction in wrong factual assertions versus the cost of unnecessary referrals |

A study of the **correct answer and its weaker alternatives** often yields a better regression test than another generation call. The [evaluation review](03-evaluation-and-robustness.md) develops this into a test protocol across schemas and conversations.
