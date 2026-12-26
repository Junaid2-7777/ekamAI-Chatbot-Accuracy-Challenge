# Ekam AI Build Sprint research dossier

**Evidence collected on 25 December 2026.** Start with the [official event](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094) or [readable listing](https://api.unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094). The product to submit is a live, public PostgreSQL support API. Its most expensive error is an invented fact. The primary engineering problem is deciding exactly what a customer meant, which live evidence supports it and when the business must involve a person.

**Submit and freeze by 28 December 2026 at 18:00 IST (12:30 UTC).** Plan for uptime through 4 January 2027. The kickoff brief names a shorter availability window. Both are documented in the [timeline](01-event.md). The official materials describe progression by score, without a verified qualifying score or named panel.

## If you have ten minutes

Start with [benchmark results](10-benchmarks.md) and [setup and verification](09-running.md). The [build plan](../plan/README.md) and [implementation log](../plan/10-build-log.md) cover the design and changes.

1. Read [the exact wire and scoring contract](02-contract.md). Two POSTs, 60 seconds for a source, 30 per turn. Unreachable services, malformed booleans or an expired handle can erase the benefit of all model work.
2. Compare [cases 4–5, 10–12, 23–24 and 26–30](04-case-audit.md). A negative backed by a complete result can score two. A correct referral scores one. A plausible number with no support can cost three.
3. Review [what a read-only role could actually see](03-practice-database.md). One standard metadata route hid every foreign key. The right catalog query recovered seven. Summing order amounts after joining lines more than doubled the total.
4. Read [Adaption Labs](07-adaption-labs.md). Keep database access, schema reasoning and verification within the service. Use the requested API for language tasks on inputs independent of the database. No credentials or account access are needed to study this dossier.
5. Inspect [the failed schema matches](research/14-local-schema-retrieval.md) and [the inconsistent snapshot](research/12-transfer-experiments.md). Correctness needs more evidence than a close name match or a successful query.

## Competition and fieldwork

| File | Question answered |
|---|---|
| [01 · Event and rules](01-event.md) | Who is eligible, what is due, which dates conflict, how to preserve originality and what still needs clarification? |
| [02 · Problem and contract](02-contract.md) | What must the API accept, return and protect? How does the scorer allocate points? Includes fingerprints of organizer files. |
| [03 · Practice database](03-practice-database.md) | What did the local PostgreSQL load reveal about keys, units, dates, duplicates, policy exceptions, missingness and privacy? |
| [04 · All 30 examples](04-case-audit.md) | What facts, constraints and changes does each turn require? What does the example set fail to discriminate? |
| [05 · Hosts and judging](05-host-and-judging.md) | What are the relationships among Ekam Apps, Ekam Internet LLP, ComWise and Unstop? What is verified about judges? |
| [06 · Participant search](06-participant-search.md) | Which public repositories, commits, posts, datasets, demos and near-matches were checked? No other attributed entry was established at the recorded times. |
| [07 · Adaption Labs](07-adaption-labs.md) | What interfaces, model IDs, constraints, token rates, privacy terms and synthetic checks matter? |
| [08 · Rights and provenance](08-use-and-provenance.md) | What stays private, what the [license](../LICENSE) permits and what public GitHub access still allows. |

## Evidence by medium

| Review | Most useful takeaway |
|---|---|
| [Papers on schema and query construction](research/01-schema-and-query.md) | Recover relationships, resolve values and select the unit being counted before composing a query. |
| [Papers on language, context and abstention](research/02-conversation-and-abstention.md) | Replace specific constraints on follow-ups. Separate uncertainty, missing information and requests for action. |
| [Papers on evaluation and robustness](research/03-evaluation-and-robustness.md) | Check more than one database state, score complete customer answers and measure the cost of each failure. |
| [Patent analysis](research/04-patents.md) and [family register](research/05-patent-families.md) | Review technical claims on linking, conversation, access checks and escalation. The register covers 29 publications across 28 family IDs. |
| [Video transcripts](research/06-video-transcripts.md) | Start with three ComWise demonstrations. The review links 88 cues from 43 videos including engineering, evaluation and language talks. |
| [Social posts, forums and public chat archives](research/07-community.md) | Practitioners report duplicate amounts, permissions, context and misleading success metrics. Includes two local SQLite checks. |
| [Engineering articles](research/08-engineering-articles.md) | Which lessons from production text-to-SQL and support systems transfer when there are no prior queries, glossary or administrator? |
| [Related repositories](research/09-repositories.md) | Compare research implementations, database tools and baseline projects without importing their solutions. |
| [Datasets and fixtures](research/10-datasets.md) | Match each benchmark to a specific failure. The median BIRD Mini-Dev PostgreSQL question was 59 words against seven here. |
| [PostgreSQL and operations](research/11-postgres-and-operations.md) | Verify external connections, SQL scope, transaction behavior, process lifetime and privacy using primary documentation. |

## Reproducible local research

| Study | Measured | Still unmeasured |
|---|---|---|
| [Practice audit](03-practice-database.md) | Eight tables, 7,626 rows and 30 checked examples. The spreadsheet and JSON versions of the examples agreed. | Bot performance. A ceiling of 55 points is arithmetic, never a result. |
| [Four PostgreSQL experiments](research/12-transfer-experiments.md) | Different payment answers under competing dates and keys, local time and ties, missing slot counts and a negative availability that never existed. | End-to-end interpretation, cross-source isolation and deployed load. |
| [32 pairs of short messages](research/13-language-stress-test.md) | 64 authored branches with expected behavior. Four meaning-changing lexical collisions reproduced, including decimal and Devanagari loss. | Accuracy of an Adaption-backed or local parser. |
| [32 field lookups on four schemas](research/14-local-schema-retrieval.md) | Compared lexical retrieval and one local CPU encoder over 48 invented labels. The table-qualified representation placed the correct field in the first three 25 times. | Generalization, query correctness or inference on a hidden schema. The prompts share four business contexts. |
| [25 practice field lookups](research/15-practice-retrieval.md) | A search over 52 column labels retrieved the chosen field among its top three on only 13 factual turns. Adding full user history changed the failure cases without increasing that total. | Whether a complete question parser, graph-based lookup and answer verifier would deliver a correct customer response. |

## Evidence discipline

- **Rules** refer to the organizer listing, its public stage record and the four-page kickoff brief, identified as B1–B4. Record disagreements and meet both where possible. Product demos and third-party mirrors cannot amend the brief.
- **Measurements** use a supplied practice file, a pinned public release or a fully described fictional fixture. No scoring source was queried. Experiments on published examples are development work. Any fresh evaluation must hold out different structures and scenarios.
- **Literature** spans 79 papers across the first three reviews, plus statistical guidance. Study-specific numbers retain their benchmark and limitations. Preprints, patents, vendor claims and anecdotes are marked or attributed separately. No rank forecast follows from external accuracy.
- **Access limits** matter. Unstop sometimes returned a JavaScript or cookie page or HTTP 403 to a direct recheck. The readable listing and initially retrieved stage record provided complementary evidence. Some archive and social links require sign-in or rate-limit visitors. The Copyright Office handbook was indexed while a direct TLS check failed. WIPO supplies a second source. Video notes identify the transcripts used and unavailable material. No restricted group was entered.
- **Missing evidence** remains missing. No named jury, rival score, hidden database type, account quota, actual semantic grader, personal registration status or accepted submission has been established. Confirm dynamic facts before relying on them.
- **Reproducibility** comes from file fingerprints, versioned links, source-specific search notes, query blocks, worked examples and experimental protocols. The original ZIP, third-party weights, transcripts, connection strings and raw customer records are deliberately outside the repository.
