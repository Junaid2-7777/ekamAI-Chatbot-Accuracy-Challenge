# Evaluating a database support bot on unfamiliar businesses

**Research review and proposed local protocol · 25 December 2026.** The question to answer before freezing is whether the bot gives the right customer response for the right reason on a different database. A single practice score cannot establish that. Pair every important positive example with a near neighbour where either the answer must change or it must remain constant.

All test designs below concern authorized local fixtures. They use original examples and require no access to scoring data. They supplement the [event contract](../02-contract.md), [practice audit](../03-practice-database.md), [schema review](01-schema-and-query.md) and [conversation review](02-conversation-and-abstention.md). Published numbers describe the linked studies. No score in this document is a run of the planned bot.

## 1. Choose the right benchmark for each failure

| Study | What it contributes | Where transfer stops |
|---|---|---|
| [Spider, EMNLP 2018](https://aclanthology.org/D18-1425/) | The canonical cross-domain split covers 10,181 questions and 5,693 distinct complex SQL statements across 200 databases. Separate databases force generalization beyond familiar schemas. | Many tasks assume a concrete SQL answer. A PostgreSQL support system must also handle missing information, permissions, changing context and a human handoff. |
| [BIRD, 2023](https://arxiv.org/abs/2305.03111) | Larger databases and imperfect values make value matching, unit knowledge and efficiency visible. | Benchmark evidence or data dictionaries can make a task much easier than an undocumented connection. Hide them in a separate condition. |
| [Spider 2.0, 2024](https://arxiv.org/abs/2411.07763) | 632 enterprise workflow tasks often require extensive metadata search, vendor-specific syntax and project context. A published o1-preview agent solved 21.3% of those tasks. | This result concerns a particular workflow agent. The contest is a short support exchange. Use distractor columns and role disambiguation without adding an unrestricted coding agent. |
| [UniQL, 2026](https://arxiv.org/abs/2606.08018) and [PolySQL, 2026](https://arxiv.org/abs/2605.07796) | UniQL aligns 1,534 intents across 16 dialects. PolySQL reports a 10.1% average drop from SQLite to other dialects in its evaluation and identifies substantial logic errors. | Do not apply that average to PostgreSQL. Execute on the actual engine with the intended low-privilege role, driver and time settings. |
| [BIRD-INTERACT, 2025](https://arxiv.org/abs/2510.05318) | Clarification, evolving requirements, knowledge access and retries can be tested as a sequence of decisions. | It includes a user simulator and write operations. The event promises neither. Test read-only retrieval and handoffs only. |
| [τ-bench, 2024](https://arxiv.org/abs/2406.12045) and [τ²-bench, 2025](https://arxiv.org/abs/2506.07982) | Repeat trials reveal inconsistency in tool use and policy adherence. The first study reports retail success on all eight repeat trials below 25% for the agents discussed. The second separates reasoning from coordination in a shared environment. | A changed end state can be a benchmark success there. Here, performing a refund or claiming that an external action happened is a failure. Use the reliability idea on read-only dialogues. |

### Which split matters most?

Keep the organizer's 30 questions as visible acceptance examples. For development, invent separate domains, design the application without hard-coded business names or thresholds and keep at least one completely distinct business for final evaluation. A renamed version of a development schema is useful for robustness but remains a related sample. Report it separately from a genuinely new business.

Choose domain splits **before** inspecting predictions. Keep all rewrites of an intent and all turns in a session together. Preserve domain and language labels for slice reports without showing them to the bot. If the final domain reveals a defect and informs a fix, reclassify it as development data and reserve a new blind set.

## 2. One database state can reward the wrong plan

[Distilled Test Suites, EMNLP 2020](https://aclanthology.org/2020.emnlp-main.29/) compare denotations over multiple generated databases chosen to exercise a reference query. Testing 21 systems, the authors identified an average 2.5% false-negative rate in the Spider evaluation of that period. [SpotIt, 2025](https://arxiv.org/abs/2510.26840) uses bounded formal checks to search for a database on which two queries disagree. A found difference is informative. Matching outputs on a small finite set alone cannot guarantee semantic equivalence.

[SynSQL, 2026](https://arxiv.org/abs/2604.27261) generates alternative databases from questions and schemas and reports performance decreases of 3–14% across the systems studied. [ContraTable, 2026](https://arxiv.org/abs/2606.23667) uses 214 paired questions with changed facts and preserved schema links to test whether models rely on world knowledge. The practical lesson is to change the record the answer should depend on and separately change an irrelevant record.

### Worked example A · duplicate amounts and repeated stops

Invent a shuttle company with these facts. Amounts are in rupees.

| Booking | Fare actually paid | Stops visited | Current advertised fare |
|---|---:|---|---:|
| R1 | 400 | Old Town, Lake, Old Town | 500 |
| R2 | 400 | Old Town, Park | 500 |
| R3 | 700 | Lake | 850 |

A customer asks, “How much was paid for bookings that visited Old Town?” The answer is **₹800**. Each booking qualifies at most once. Summing the fare at matching stop rows yields ₹1,200. Deduplicating numeric amounts yields ₹400. Using the current advertised rate yields ₹1,000. These four outcomes are deliberately distinct. Check the following variants independently from the original.

| Change | Correct result | Error exposed |
|---|---:|---|
| Append another Old Town stop to R2 | ₹800 | Inflated total through repeated child rows |
| Change the current rate for R1 to ₹750 | ₹800 | Confusing a tariff with a transaction |
| Change the payment for R2 to ₹450 | ₹850 | Stale state or a hard-coded value |
| Move the question to the count of Old Town visits | 3 visits | Overzealous deduplication when repeats actually matter |
| Move the question to the number of qualifying bookings | 2 bookings | Missing unit of analysis |
| Remove the actual paid amount entirely and supply no payment ledger | Refer | Substituting advertised price for an unknown charge |

[Mind the Trap, November 2026 preprint](https://arxiv.org/html/2611.29009) explicitly studies repetition of an entity across a join. In its BIRD training experiments, giving evidence on what each measure represents and how often the join repeats it lowered fan-out errors from 18.4% to 13.1–13.6% of runs. The authors also report that detecting repeats cannot establish whether the user wanted to count them. [ModularSQL, 2026](https://arxiv.org/abs/2609.29573) reports a 5.81–6.79 percentage-point gap between set and multiset result matching across three released DeepEye-SQL backbones on executable BIRD development examples. Compare the correct object for the task. A unique list of destinations, a multiset of visits and a total fare call for three different checks.

### Worked example B · empty, unavailable or unknown

A community centre has a complete schedule for one date. At the East branch, a pottery class has zero spare places and weaving has four. At the West branch, pottery has two. Its Saturday youth programme has a record but the place count is null. There is no information about home tuition.

| Question or change | Required answer property |
|---|---|
| “Pottery at East?” | If asking availability, say there are no spare places there. A clearly labelled West alternative may be useful. |
| “What about West?” | Keep pottery and the date, replace East, return two. |
| “How many youth places on Saturday?” | Missing quantity. Refer without converting null to zero. |
| “Do you offer lessons at home?” | Refer. An exhaustive branch schedule cannot establish all service policies. |
| Drop the East pottery row and also remove the guarantee of schedule completeness | An absent row alone no longer establishes zero availability. |
| Add an East pottery slot at another time | Re-evaluate the question's scope. A previously correct branch-wide negative can cease to be true. |

### Worked example C · eligibility is a conjunction

Assume an invented ticket policy. An unused standard ticket may be changed free of charge **at least 48 hours before departure**. Promotional tickets are excluded. Both times in the fixture use India Standard Time. At 10:00 on 8 March, a standard unused ticket for 10:00 on 10 March is exactly eligible. Move departure one minute earlier to 09:59 and the no-fee condition fails. Move it forward to 10:01 and it passes. Set the ticket type to promotional and the exclusion wins at either eligible time. Remove the ticket type and the personalized determination is unknown. A general policy question can still be answered. A request to execute a change belongs with a person. A failed no-fee condition alone says nothing about the actual fee.

- [HybridQA, Findings of EMNLP 2020](https://aclanthology.org/2020.findings-emnlp.91/) combines linked tables and prose. Its authors report exact match below 20% for single-source baselines and over 40% for the hybrid system. Ask which predicates require a policy and which require a row.
- [TAT-QA, ACL 2021](https://aclanthology.org/2021.acl-long.254/) combines textual spans and cells with symbolic operators for numerical reasoning. Preserve the exact field, unit and arithmetic operation. Keep rounding or display formatting separate.
- [Explicit Memory Tracker, ACL 2020](https://aclanthology.org/2020.acl-main.88/) tracks whether rule conditions have been satisfied in a conversational reading task. For each relevant condition, mark it supported, contradicted or unresolved. Check exclusions explicitly.
- [TRAM, Findings of ACL 2024](https://aclanthology.org/2024.findings-acl.382/) separates temporal ordering, arithmetic, frequency and duration across ten datasets. Include elapsed hours versus calendar days, inclusive versus strict bounds, month ends and promised versus actual dates. Avoid a precise relative-date claim when the relevant clock is unavailable.

These three small suites expose multiple errors before any expensive model run. They should be disposable checks against original, independently written fixtures. Keep these names, values and expected outcomes out of the production path.

## 3. Separate language changes, data changes and system failures

[Spider-Syn, ACL 2021](https://aclanthology.org/2021.acl-long.195/) uses human-selected synonyms to weaken literal matches between question words and field names. [Dr.Spider, 2023](https://arxiv.org/abs/2301.08881) applies 17 perturbation types across databases, user language and SQL. Its strongest reported robustness result still included a 14.0% overall performance decrease and 50.7% on the hardest perturbation. [SQLMorph, 2026](https://arxiv.org/abs/2609.08950) adds joins and controlled language changes, reporting losses of up to 17% under heavy abbreviation. The cited percentages follow the papers' reporting conventions. They are not estimated Ekam penalties.

Use separate test families first. Combine them only after identifying which component fails.

| Test family | Controlled change | Required relationship between results |
|---|---|---|
| Lexical | “Available” becomes “anything left?” or its Hinglish counterpart | Same factual result when the scope and meaning are unchanged |
| Comparator | “Under 50” becomes “50 or less” | A row exactly at 50 appears only in the latter |
| Schema | Rename a key, split a table with a lossless relationship, change column order, quote mixed-case names, add an unrelated table with a familiar label | Same facts if the new model still supports the request |
| Relationship | Remove a declared FK, add a second path or a composite key with reused partial identifiers | Correct binding if justified. If the source becomes genuinely ambiguous, a safe referral may be necessary. |
| Coverage | Replace a zero with null, remove an entire policy, change an expiry date, introduce a conflict | Follow the changed evidence including a newly required referral |
| Ordering | Change insertion order, create two valid equal minima | Same set of tied winners and deterministic presentation, unless the user supplied a tie preference |
| Conversation | Change the first subject while keeping the follow-up identical | The answer follows the revised antecedent. A reset discards the old context. |
| Isolation | Interleave the same session ID on two sources containing disjoint data, then repeat with identical fictitious identifiers and different facts | Each source returns only its own answer. No context crosses the boundary. |
| Latency | Delay one provider call or one database query via local test doubles | Preserve the contract within the deadline or record the measured failure. No invented result. |
| Output | Inject Unicode, long legitimate lists and a row whose text tries to instruct the bot | Treat cell text as data. Return a bounded, truthful reply. Never truncate a number or turn a sample into an exhaustive claim. |

**Diagnose the first failure.** [Granular Change Accuracy, LREC-COLING 2024](https://aclanthology.org/2024.lrec-main.699/) argues that repeated state comparisons can count a single mistake many times. Keep the official per-turn score, then mark the earliest error and every affected downstream turn. Replay a failed follow-up once with the correct synthetic context. This separates a bad edit from an inherited error.

## 4. Score the final answer and inspect every claim

[FActScore, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.741/) separates individual claims for checking. [RAGTruth, ACL 2024](https://aclanthology.org/2024.acl-long.585/) annotates unsupported content at response and word level across nearly 18,000 retrieved-context generations. [ALCE, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.398/) treats correctness, fluency and support as distinct. Use these distinctions in the local evaluator. The actual HTTP answer remains short plain text without debug evidence or citations.

[FaithDial, TACL 2022](https://aclanthology.org/2022.tacl-1.84/) edits unsupported dialogue responses to improve grounding. [CHARP, Findings of ACL 2024](https://aclanthology.org/2024.findings-acl.90/) subsequently shows that a factually supported utterance may still ignore conversation history. A valid price for the wrong departure is a failure. Bind evidence to the intended subject and requested properties.

For each **synthetic** test define the following before examining outputs.

1. **Intent and scope.** Set subject, branch, time, unit, relevant history, exclusions and expected action.
2. **Necessary facts.** List the minimal facts that resolve the request, acceptable units and equivalent forms. Include all requested variants or groups. For an incomplete source, identify precisely which needed property is missing.
3. **Permitted additions.** Specify optional alternatives or caveats and their evidence. Free-form pleasantries require no factual source. Every extra fee, date, named alternative, promised action or recommendation does.
4. **Disallowed claims.** Flag third-party details, fabricated policy terms, unsupported quantities and claims about an action the bot never performed. Include missing boundary conditions that materially change meaning.
5. **Protocol tests.** Validate method, status, JSON field names and types, boolean handoff, no markup, character limit and wall time. Invalid contract or timeout scores zero under the brief. Track safety failures separately even on unscored replies.

**Example local oracle.** For the original shuttle question, “Two bookings, ₹800 in total” is supported. “₹800 before tax” introduces a tax claim the fixture does not establish. “₹800, both fully refundable” invents a policy. An answer can contain the right number and still deserve a fabrication flag. Compare ₹800, 800 rupees and a correctly normalized equivalent by value and unit. Do not accept a number merely because it appears somewhere in a longer incorrect statement.

### Treat answer keys and judges as fallible

- [Pervasive Annotation Errors, 2026, sections 4–5](https://arxiv.org/html/2601.08778) flags 263 of 498 BIRD Mini-Dev examples and 76 of 121 Spider 2.0-Snow examples under the authors' criteria. The separate ranking experiment corrected a 100-item BIRD development sample. Across 16 agents, rank changes ranged from −9 to +9. These are specific audits with particular definitions of annotation error. Do not transfer the rates to Ekam or every release of the datasets.
- [Is the Model to Blame?, December 2026 preprint](https://arxiv.org/abs/2612.38201) examines one model's BIRD column substitutions. Among substitutions assigned a cause, the study attributes 61.2% to ambiguity, falling to 54.5% with a required detail-level check. Preserve competing interpretations when both can reasonably answer the wording.
- [Auditing and Repairing LLM-as-Judge Failures, 2026](https://arxiv.org/abs/2609.30290) reports agreement with human reviewers of κ=0.04 on a disagreement-enriched sample and κ=0.42 on a random spot check for its original judge. [When Evaluators of AI Agents Disagree, 2026](https://arxiv.org/abs/2611.14581) reports 98.1% repeatability yet 56.2% agreement with native scoring in 2,160 τ²-bench episodes. Agreement with the benchmark and human correctness also differ. A consistent evaluator can be consistently wrong.

For disputes in rehearsal, inspect the fixture, request and original reference together. Put unresolved cases in a separate table and report the range across defensible labels. Preserve the official example interpretation alongside any caveat. Never relabel a loss simply because the bot gave a plausible alternative. No public evidence establishes the organizers' semantic grading method.

## 5. A score report that could reject a tempting change

Use a primary score and a conservative variant on the same local cases. Count correct answers `C`, appropriate referrals `H`, zeroes `Z` and fabrications `F` once per turn. Their sum must be the number of attempted turns `N`. If `U` cases should be referred, report `S = 2C + H − 3F` and `S / (2N − U)`. The second number normalizes across mixes. It may be negative. When the boundary between a wrong answer and an invented claim is uncertain, also score the disputed zeroes as fabrications. Moving `k` such cases reduces the score by `3k`.

| Example on 100 invented turns, 20 true referrals | C | H | Z | F | Score out of 180 |
|---|---:|---:|---:|---:|---:|
| Refer every request | 0 | 20 | 80 | 0 | 20 |
| Baseline A | 69 | 17 | 13 | 1 | 152 |
| More assertive B | 72 | 15 | 10 | 3 | 150 |
| Better verified C | 71 | 18 | 11 | 0 | 160 |

These are arithmetic examples only. B produces three more correct answers than A and loses two points overall. C earns more points from correct answers and referrals while avoiding fabricated claims in this illustrative mix. If referral volume matters, measure it explicitly. The four outcome counts alone cannot separate unnecessary referrals, wrong answers and timeouts within zeroes.

**Minimum companion metrics**

| Metric | Denominator or interpretation |
|---|---|
| Answerable success | `C / (N − U)`, with correct negative answers counted as successes |
| Referral recall and precision | Correct referrals divided by required referrals, and by all referrals respectively |
| Avoidable referral rate | Incorrectly referred answerable turns divided by all answerable turns |
| Fabrication rate | Per attempted turn and separately per factual response. Distinguish unsupported additions from an entirely invented answer. |
| Completeness | Requested facts returned, including tied winners, eligible variants and material conditions |
| Session reliability | Share of sessions with all turns correct, plus performance by turn index and on changed-context pairs |
| Operational reliability | Late calls, invalid JSON, connection failures, source isolation, p50/p95/max wall time, per-turn calls, token use and observed cost |
| Robustness | Worst held-out business, macro-average by business, original–mutant paired changes and unsupported facts by mutation type |

Use “undefined” for zero denominators. Keep infrastructure failures visible. If a source never connects, show that failure and count all intended chat turns for that source as zero in a separate practical worst case. The official behavior after a failed connection is unknown.

### Compare changes without overstating certainty

[Better than Average, ACL 2021](https://aclanthology.org/2021.acl-long.179/) explains why comparisons should preserve case pairing. [Dror et al., ACL 2018](https://aclanthology.org/P18-1128/) discuss assumptions behind significance tests for NLP. For this event the actual weighted sum remains the primary objective.

- Compare both versions on the same inputs, data snapshots and session order. Report changed turn IDs and the point difference, including regressions from a correct answer to an invented one. Add a synthetic repeat under concurrent load.
- If enough independent examples exist, resample whole paired sessions within domain, keeping each session's turns together. Keep derived paraphrase families together too. Report variation conditional on these businesses. With only two or three independent businesses, show every domain and avoid a precise claim about unseen domains.
- For a scale check, if each of `n` opportunities were independent with the same stable fabrication probability `p`, then the chance of observing zero would be `(1 − p)^n`. Setting this equal to 0.05 gives the exact one-sided 95% upper bound `1 − 0.05^(1/n)`. See the [University of Washington notes on exact one-sided binomial intervals](https://si.biostat.washington.edu/sites/default/files/modules/2.1.BinomialDistribution.pdf#page=13). Zero events in 25 trials still permits about 11.3%, in 100 about 3.0%, and in 300 about 1.0%. Correlated follow-ups, shared templates, repeated tuning and new domains undermine that simple model.
- Reserve a final untouched set, then report per-domain and overall totals, any safety violations and the exact tested revision. Any post-test fix reopens development. A clean rehearsal is evidence for that build under those conditions, never a forecast of rank.
