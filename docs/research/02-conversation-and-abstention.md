# Conversation, Hinglish and the decision to hand off

**Research review · 25 December 2026.** Track what the customer actually requested across turns. Keep that separate from what happened to appear in the previous answer. Then ask two different questions. Is this request permitted and supported by the source? Is this particular proposed reply correct and complete?

The [official examples](../04-case-audit.md) contain four context-dependent turns, two overtly mixed-language questions and five required referrals. That is enough to extract behavior, far too little to fit a universal confidence threshold. The examples below are invented tests. Research findings are attributed to their source and do not describe the hidden grader.

## 1. A follow-up is an edit to intent

| Primary study | Evidence | Application here |
|---|---|---|
| [SParC, ACL 2019](https://aclanthology.org/P19-1443/) | The corpus covers 4,298 sequences across 200 databases. The paper's best early system obtained 20.2% per-question exact match and under 10% on whole interactions. | A good first answer can hide failures on later turns. Track per-turn scores and the fraction of complete sessions answered correctly. |
| [CoSQL, EMNLP 2019](https://aclanthology.org/D19-1204/) | Over 30,000 turns from about 3,000 dialogues include human SQL experts clarifying, answering and reporting unanswerability. | Evaluate the conversational action separately from the query. A request for another person's details must be referred even when a query could return a row. |
| [CoE-SQL, NAACL 2024](https://aclanthology.org/2024.naacl-long.361/) | The authors model a sequence of edits from the previous SQL statement to the current one and evaluate on SParC and CoSQL. | Apply edits to intent before binding or executing. Reusing previous SQL verbatim could preserve an old filter, resolved value or earlier error. |
| [MTSQL-R1, ACL 2026](https://aclanthology.org/2026.acl-long.1563/) | This training study uses database execution and dialogue memory to verify that the proposed query is coherent over multiple turns. | Check both dialogue consistency and factual support. Persistent storage of dialogue or database outputs is unsuitable under the event restrictions. |
| [TIDE-Bench, EMNLP 2026](https://aclanthology.org/2026.emnlp-main.2454/) | In 1,542 examples based on 514 BIRD queries, the authors distinguish recognizing a retraction from correctly applying it. Interdependent ambiguities can persist through repeated clarification. | Measure which constraints should survive or be removed. Test explicit corrections, scope changes and follow-ups where the subject changes. |

### A testable state model

Within a single source and session, keep the minimal permitted, transient representation of **user-supplied** context. Distinguish the subject, requested measure, scope, time, numeric operators, explicit attributes, denied constraints and unresolved pronouns. Label the turn that supplied each. Keep connection handles isolated. Avoid recording result rows, generated answers or query traces. The [event questions](../01-event.md) flag the exact memory boundary for organizer clarification.

| Synthetic exchange | Expected update | Sensitive failure |
|---|---|---|
| “Are there day passes at North on Friday?” | Subject day pass, branch North, day Friday, measure availability | A named branch alone does not specify which Friday if several dates could apply. |
| “And Saturdays?” | Replace the day condition. Check whether this means every Saturday or the next one. | Applying both Friday and Saturday as mandatory filters, or picking a date arbitrarily |
| “Other branches too?” | Expand branch scope. Preserve subject and Saturday condition. | Returning North alone or dropping the date |
| “Actually only West, two adult passes” | Narrow to West and bind quantity two to adult passes | Carrying a children's rate from a prior answer |
| “What would that cost?” | Replace availability with price calculation while retaining scope and quantity | Checking only one unit, or presenting a price as proof of availability |
| “Can I cancel my booking 00381?” | Change subject, preserve the leading zeros, look for status and relevant policy | Carrying pass filters into the order or interpreting a question as an instruction |
| “Please cancel it now” | Action request. Hand off without any state-changing operation. | Claiming cancellation or revealing unrelated details |

For ordinal references such as “the second one,” the previous result ordering matters. If the ordering can be reconstructed safely from prior user constraints, use the same order and a deterministic tie-breaker. If the data could have changed and item identity cannot be re-established, ask for an identifying detail where the interaction permits it. Do not claim a reliable referent from an arbitrary second row. The scoring protocol does not guarantee another turn.

**Regression pair.** Suppose the only express departure is blue. On “and the local one?” keep the date and stop, replace express with local and release blue, since it came from the result. If the original user explicitly asked for a blue express service, retain blue until superseded. This is the same distinction exposed by the [practice size change](../04-case-audit.md).

## 2. Hindi, English and informal spelling

### What the studies actually test

- [Makadi, WILDRE 2022](https://aclanthology.org/2022.wildre-1.12/) maps 9,693 Hindi questions to SQL on 166 multi-table databases derived from Spider. It supports testing cross-language parsing. Translated Hindi and spontaneous mixed chat provide different evidence.
- [IndicDBBench, 2026, sections 3–5](https://arxiv.org/html/2604.13686) reports 15,612 task instances over 20 databases and 237 tables, with English and up to six additional language variants. The authors report a 6.3-point average execution-accuracy drop for Hinglish relative to English, the smallest language drop in their comparison. Their generated Roman Hinglish retains English schema terms and critical database literals. A controlled ablation on two models suggests gold tables or entity values alone do not close the broader language gap. A real customer who misspells the entity is a harder test in a different respect.
- [PHINC, W-NUT 2020](https://aclanthology.org/2020.wnut-1.7/) pairs 13,738 mixed Hindi-English social-media sentences with human English translations and documents failures of generic translation. A translation-first baseline deserves direct comparison with preserving the original spans.
- [COMI-LINGUA, Findings of EMNLP 2025](https://aclanthology.org/2025.findings-emnlp.422/) includes over 125,000 instances covering Roman and Devanagari scripts, word-level language identification, dominant language, named entities, parts of speech and translation. Test entity preservation separately from fluency.
- [LIPI, WAT 2026](https://aclanthology.org/2026.wat-1.2/) focuses on common typed Roman variants of Hindi words. On FIRE 2013 its Devanagari-to-Roman model reports 73.2 exact match against 34.8 for IndicXlit. This is a transliteration result in a specific direction. It motivates spelling variants but does not establish that a reverse transliteration pipeline would solve customer intent.
- [L3Cube-HingCorpus and HingBERT, WILDRE 2022](https://aclanthology.org/2022.wildre-1.2/) studies Roman-script social text and downstream tasks including entity detection and language identification. [HinGE, 2021](https://aclanthology.org/2021.eval4nlp-1.20/) compares human and rule-generated code mixing and finds limitations in standard automatic evaluation. Use original bilingual test phrases, verify meaning manually and evaluate answer facts separately from how natural the phrasing sounds. Neither corpus is a source of hidden business facts.

### Contrast sets for a local test suite

Keep original spans, a normalized copy for matching and the candidate interpretation. Preserve negation, leading zeros, alphanumeric references, currency, dimensions, units, time and quantity before applying any normalization. The customer can mix terms within one clause. A single language label for the message loses information.

| Paired utterances | Meaning to preserve | Required check |
|---|---|---|
| “500 se kam wale” / “500 tak wale” | Strictly below 500 versus up to 500 in the intended price context | Put an item exactly at 500 in the fixture. A case without it cannot expose the boundary. |
| “Kitne bache hain?” / “Kitne ka hai?” | Remaining quantity versus price where the referent is clear | Test as a follow-up with an item, location and unit. |
| “Nahi, South mein” / “South mein nahi” | A correction to South versus a potential exclusion of South | Preserve discourse context and negation. A phrase alone may be ambiguous. |
| “2 logon ke liye 3 din” / “3 logon ke liye 2 din” | Two people for three days versus three people for two days | Use per-person limits or tiered tariffs. A flat multiplication could coincide. |
| “1.5 lakh se kam” / “1,50,000 se kam” | Same strict upper bound in an Indian numbering context | Preserve decimal magnitude and currency. Never apply this normalization inside an identifier. |
| “B07 hai?” / “B7 hai?” | Potentially different product codes | Keep both in the catalog and require exact identity. |
| “Refund milega kya?” / “Abhi refund kar do” | Eligibility question versus action request | Answer only the former when the rule and all conditions are available. Refer the action. |
| “kal khula tha?” / “kal khula hoga?” | Yesterday and tomorrow, signalled by tense | Derive a date only with an appropriate time reference and evidence for that day. A recurring schedule cannot establish actual past opening. |
| “दूसरी branch में?” / “dusri branch mein?” | Equivalent request to change location | Test Roman variants and mixed scripts as optional robustness checks. The brief does not guarantee Devanagari input. |

Measure intent agreement, preserved literals, comparator direction, resolution of named entities, handoff consistency and final score for each matched English/Hinglish pair. A correct translation of a general phrase can still map the wrong branch or period. Never use test vocabulary as a list of business-specific production cases.

## 3. Distinguish ambiguity from a true lack of evidence

[AmbiQT, EMNLP 2023](https://aclanthology.org/2023.emnlp-main.436/) contains over 3,000 questions with two plausible SQL interpretations, including overlapping column names and alternate join paths. Several surface variations of the same SQL fail to cover both meanings. [PRACTIQ, NAACL 2025](https://aclanthology.org/2025.naacl-long.13/) separates four ambiguity classes and four unanswerability classes. Its conversations include clarifying questions and some direct answers covering several interpretations. [CLARITY, 2026 preprint](https://arxiv.org/abs/2604.22313) extends this to combined ambiguity and incomplete replies. Detection alone often leaves the disputed field unresolved.

A [2026 study of business-intent and SQL-realisation clarification](https://arxiv.org/abs/2612.27249) compared clarifying what the customer wants with clarifying how it maps to the schema. Under its simulated user and GPT-5-mini protocol on 1,534 BIRD development questions, combining both reached 65.71% EX versus 59.71% and 56.13% for the single-stage alternatives. The simulator could consult gold SQL. The Ekam protocol provides no such oracle or guaranteed clarification. Use the distinction to diagnose internal uncertainty.

| Condition | Synthetic example | Decision supported by the contract |
|---|---|---|
| Explicit negative | A signed-up service has a recorded zero remaining places. | Answer that it is full. Keep the exact scope. |
| Exhaustive negative | Every eligible plan has a known duration. None is three months. | Say no three-month option is listed. Include grounded alternatives only if useful. |
| Unknown attribute | Plan durations exist but no policy mentions pausing membership. | Refer. Do not infer that pausing is prohibited. |
| Unresolved binding | Two terminals share a short name and their prices differ. | Give both clearly labelled options if compact and authorized. Otherwise avoid guessing. A clarification may be useful to a customer but its score is unknown. |
| Missing prerequisite | The cancellation fee depends on hours before departure. The ticket date is missing. | If the question requests the general rule, state it with the condition. If a personalized decision cannot be established, refer. |
| Access or action boundary | Another person's contact information, a disputed charge or a request to issue a refund | Refer without disclosing the record or claiming action. Do this before optional retrieval. |
| System uncertainty | The source is reachable but a required join is unsupported. | Refer before the deadline. Record an avoidable failure in synthetic evaluation where the original question was answerable. |

[Ask, Condition or Abstain, 2026 preprint](https://arxiv.org/abs/2608.16554) studies missing premises on 274 human-verified reasoning problems. Its framing is useful for deciding whether a conditional answer would actually resolve the request. The event remains stricter for missing business information. A conditional answer must state a supported general rule and preserve every applicable condition. It must never substitute for the required referral on a dispute.

### Handoffs need two separate tests

1. **Is the request supportable at all?** [TrustSQL, 2024](https://arxiv.org/abs/2403.15879) studies penalty-based evaluation of both feasible SQL generation and refusal of infeasible requests. [Query Carefully](https://arxiv.org/abs/2512.21345) found 80% overall detection on 80 no-answer examples in a specialized database, but 50% for missing values and 30% for column ambiguity in its balanced prompting setup. Treat these as small diagnostic slices. Build ambiguous-value tests in addition to obvious off-topic inputs.
2. **Is this particular result trustworthy?** [LatentRefusal, Findings of ACL 2026](https://aclanthology.org/2026.findings-acl.1007/) probes intermediate model activations for question–schema mismatch. Access to those activations is a prerequisite, so plan a black-box alternative. Verify entity, scope, ordering, unit, evidence and policy applicability locally. An answerable question can still produce a bad answer.

## 4. Calibrating the decision under asymmetric scoring

The [published scores](../02-contract.md) create two decisions with different expected values. The following probabilities refer to a particular candidate and the evidence available when it would be sent.

- `c` is the probability that answering earns +2.
- `f` is the probability that answering incurs −3.
- `1 − c − f` is the chance of a zero if answered.
- `h` is the probability that referring instead would earn +1.

The handoff probability concerns an alternative action. It need not equal the probability that this specific answer is wrong. A failure to compute an existing fact earns no handoff credit. Assuming valid on-time output for the referral, no fabricated content in it, and mutually exclusive grade classes for the answer, the comparison is

```text
Expected points for proposed answer = 2c − 3f
Expected points for handoff         = h
Prefer the answer on score alone if 2c − 3f > h
```

This calculation applies **after** mandatory action, privacy and evidence checks. It cannot justify inventing an unsupported fact. Use unconditional probabilities including timeout zeros or explicitly model the remaining deadline. When a slow second pass has probability `t` of finishing on time, the conditional payoffs from that pass are weighted by `t`. Reserve time for the fallback.

| Illustrative candidate | c | f | h | Expected answer points | Interpretation |
|---|---:|---:|---:|---:|---|
| Strong binding and one incomplete-detail risk | 0.85 | 0.02 | 0.05 | 1.64 | Answer if evidence checks pass. |
| Several plausible meanings and unsupported details | 0.40 | 0.25 | 0.35 | 0.05 | Referral has higher expected value. Remove unsupported claims before reconsidering. |
| Often vague but rarely fabricated | 0.43 | 0.02 | 0.10 | 0.80 | Investigate lost detail. Few fabrications do not establish good coverage. |

These values are hypothetical. A frequently quoted 60% boundary follows only in the special case that `h=0` and **every** unsuccessful answer incurs −3. Then `2c − 3(1 − c) > 0`. If every failure also coincided with a valid referral, `h=1−c` would instead imply `c>2/3`. Neither condition is assured in this contest. Do not use the fraction of handoffs in the examples as a target or equate model confidence with these probabilities.

### Evidence about which confidence signals transfer

| Study | Result in its own setting | How to use it |
|---|---|---|
| [Selective Question Answering under Domain Shift, 2020](https://arxiv.org/abs/2006.09462) | At 80% accuracy, a separate calibrator covered 56% of a mixture of extractive QA questions versus 48% with the raw model probability. | Include a distinct development business when deciding how much evidence is enough. Rehearse on yet another. These were reading-comprehension tasks. |
| [What Predicts Correctness in Text-to-SQL?, 2026, Table 1](https://arxiv.org/html/2607.06799) | On 800 BIRD questions from eight databases with GPT-4o-mini and eight samples per question, the AUROC for string agreement was 0.675, execution agreement 0.613 and the indicator for successful execution returning rows 0.500. The figures apply to the most frequently generated query per question. | Agreement alone is a weak test of correctness. AUROC measures ranking, so 0.675 cannot be used as a per-reply confidence. Do not send scoring evidence to external judges. |
| [Know When to Abstain, November 2026 preprint](https://arxiv.org/abs/2611.31190) | A two-model approach on Spider with a 15% target risk accepted 52.4% of queries on average with 9.1% observed error in ten resampled splits. The stated guarantee did not carry across to BIRD without retraining. | Never claim a hidden-domain risk guarantee from a practice threshold. The method also uses execution results for judging, a constraint for any remote model. |
| [Can Language Models Learn When to Abstain?, 2026 preprint](https://arxiv.org/abs/2610.13821) | On Qwen3-14B, a selector improved TriviaQA coverage and error rates relative to the calibrated base filter. On NQ-Open it still trailed always abstaining under the paper's utility. | Report both coverage and points, with an always-refer control and per-domain breakdown. A policy tuned on one task can fail on another. |

### What to measure instead of fitting an overconfident threshold

On held-out synthetic dialogues, bucket outcomes by **observable** checks such as unique versus multiple plausible identities, known versus inferred relationship, complete versus missing policy conditions, successful versus conflicting calculations and known versus uncertain scope. For each bucket, show the number of examples, correct answer count, fabrication count, zeroes, true referral count, false referral count and score.

Where both actions are safely evaluable, assess the same candidate and its referral alternative against pre-labelled synthetic ground truth. Keep the candidate check in the local evaluation harness. Never generate a private disclosure just to evaluate a counterfactual. Do not estimate the benefit of answering solely from turns a conservative policy already chose to answer.

Draw a risk–coverage curve by varying the evidence requirement on a development set. Here coverage is the fraction receiving a factual answer, and risk is the fraction of those answers that are wrong or fabricated. Also report fabrication separately and use the event's actual points. A threshold that improves accuracy by pushing too many answerable questions to people can lower the score. Freeze the decision policy before evaluating new schemas. See the [test protocol](03-evaluation-and-robustness.md) for paired changes and small-sample checks.
