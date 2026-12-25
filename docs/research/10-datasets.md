# Datasets, benchmarks and practice databases

**Recommendation.** Spend the first testing hours on the official pack, a new small PostgreSQL fixture with deliberately different semantics, and paired counterexamples. Use a few public datasets to widen the failure taxonomy. A large SQL benchmark alone is a weak proxy for a brief, multilingual support conversation.

Reviewed 25 December 2026. Counts below are from the linked releases unless explicitly described as measurements. The package, its code, data, annotations, upstream databases and model weights may have different terms. A source link is for research. No outside dataset or reference solution is redistributed under the repository license.

## Measured mismatch between two available test sets

The [current BIRD Mini-Dev release](https://huggingface.co/datasets/birdsql/bird_mini_dev) has a [pinned manifest](https://huggingface.co/datasets/birdsql/bird_mini_dev/blob/5b256b5a9c17478f06ed6912612e9a14d17065c8/data/manifest.json) and [PostgreSQL annotations](https://huggingface.co/datasets/birdsql/bird_mini_dev/blob/5b256b5a9c17478f06ed6912612e9a14d17065c8/data/mini_dev_postgresql.jsonl). I read the 524,715-byte JSONL in memory and matched SHA-256 `ff8b561724d8e643bc906434e9e612cc43a782a385764f1c288ffe82c73cbc2c` to the manifest. I did not execute the third-party queries, load its business data, train any model or measure a bot on it.

| Measurement | Ekam practice | BIRD PostgreSQL, pinned Mini-Dev 1024 |
|---|---:|---:|
| Messages or questions | 30 | 500 |
| Database IDs | 1 | 11 |
| Minimum whitespace-separated words | 3 | 12 |
| Median words | **7** | **59** |
| Maximum words | 15 | 277 |
| Eight words or fewer | 20 | 0 |
| Explicit annotated handoffs | 5 | No such field |

For reproduction, apply `len(text.split())` to each organizer `message` and BIRD `question` and take the ordinary median. Each line in the latter has a unique question ID and a unique question string. 365 records have a nonblank evidence field after trimming. The difficulty labels are 460 challenging, 32 moderate and 8 simple. The smallest database contributes 14 questions and the largest 86. Macro-averaging databases therefore matters.

Case-insensitive whole-word scans of the SQL field give 389 rows containing JOIN, 170 containing two or more JOIN tokens, 292 with COUNT, 181 with DISTINCT, 174 with GROUP BY, 184 with ORDER BY, 112 with SUM and 73 with AVG. These overlapping lexical counts are **not parsed operator counts**. They indicate a useful source of difficult arithmetic and join patterns. A development run that supplies gold evidence or the provided schema prompt would enjoy information absent at Ekam kickoff.

The [Mini-Dev repository](https://github.com/bird-bench/mini_dev) discusses several releases, including a V2 description with totals that do not reconcile by simple addition. The October 2026 update says annotations changed across three SQL dialects. Use the manifest for a chosen revision. The three dialects are translations of the same 500 IDs here. Keep equivalent cases together in a split. The card labels the release CC BY-SA 4.0.

## Highest-value benchmarks by failure

| Source | What is available | Use here | Limitation and rights signal |
|---|---|---|---|
| [Organizer practice pack](../02-contract.md) | 8 tables, 7,626 rows, 30 turns in 26 sessions | End-to-end smoke test, including inequalities, alternatives, dates and policy exceptions. | The reference set is visible during development. Keep private raw inputs. See the [case audit](../04-case-audit.md). |
| [IndicDBBench paper](https://arxiv.org/abs/2604.13686) and [IndicDB project](https://github.com/AviralDawar/multilingualText2Sql-Indic-) | Paper reports 20 databases, 237 tables and 15,612 tasks. Repository describes English-coded data and seven forms including Hinglish. | Pair English and Hindi-English messages about the same data. Check whether the operation, polarity, numeric role and output stay correct. | Verify version alignment before comparing counts. Translation preserving schema tokens is easier than noisy code-switching. No standard dataset license was confirmed in the inspected project metadata. |
| [PRACTIQ paper](https://aclanthology.org/2025.naacl-long.13/) and [project](https://github.com/amazon-science/conversational-ambiguous-unanswerable-text2sql) | Four ambiguity classes, four unanswerability classes and conversations with clarification. | Make multiple interpretations explicit, then test direct, safely scoped answers versus referral. | The benchmark can assume a helpful clarification turn. A scored customer may never send one. The project requires separate Spider data for generation. |
| [TrustSQL](https://github.com/glee4810/TrustSQL) and [paper](https://arxiv.org/abs/2403.15879) | Feasible and infeasible questions over ATIS, Advising, Spider and EHRSQL. Its Spider table reports 527 of each kind on test. | Measure the ability to reject unanswerable tasks independently of answering feasible ones. | Balanced splits and a different penalty cannot set a deployment threshold. Prefer public non-sensitive portions, check upstream rights separately. Repo label CC BY 4.0. |
| [TriageSQL](https://github.com/yszh8/TriageSQL) | Five intention categories ranging from social conversation to absent data or a task SQL cannot express. | Separate unavailable data, unclear wording, non-query operations and genuine retrieval requests. | The output contract collapses many reasons into one handoff flag. Repository label CC BY-SA 4.0. |
| [AmbiQT](https://github.com/testzer0/AmbiQT) and [paper](https://aclanthology.org/2023.emnlp-main.436/) | Several thousand requests with competing SQL interpretations. | Test same-name attributes, competing paths, duplicated entities and ambiguous metrics. | Finding two candidates does not decide which response a customer needs. Project label MIT, verify underlying data. |
| [SParC](https://yale-lily.github.io/sparc) | 4,298 question sequences, more than 12,000 individual questions. | Track intent edits, removal of filters, carry-over and per-session correctness. | Cross-domain SQL labels cannot establish natural-language answer quality. CC BY-SA 4.0. |
| [CoSQL](https://yale-lily.github.io/cosql) | About 3,000 dialogues, over 30,000 turns and 10,000 annotated SQL queries on 200 databases. | Distinguish direct answers, follow-up questions and conversational context. | Spider family overlap prevents treating all three releases as independent unseen schemas. CC BY-SA 4.0. |
| [Dr.Spider](https://github.com/awslabs/diagnostic-robustness-text-to-sql) | 17 perturbation sets involving schema, question or SQL. | Compare before and after renames, paraphrases and structural changes. | Recheck that the desired answer still holds after each transformation. Repository has separate code and annotation licenses. |
| [BIRD-Interact](https://bird-interact.github.io/) and [repository](https://github.com/bird-bench/BIRD-Interact) | 600 tasks with executable tests, plus 300-task SQLite and PostgreSQL lighter variants. | Examine what questions require a clarification and which operations require a person. | Interactive agents may ask for help or write. Restrict adaptation to safe read scenarios. The simulated user's cooperation is a different assumption. |

## Additional breadth

| Source | Useful coverage | What to avoid |
|---|---|---|
| [Spider 1.0](https://yale-lily.github.io/spider) | 10,181 questions, 5,693 distinct complex SQL queries, 200 databases. Check unfamiliar schema names and relational structure. Published CC BY-SA 4.0. | Reusing a frequent public test database as proof of generalization. |
| [Spider 2.0](https://spider2-sql.github.io/) | 632 enterprise-style tasks. Use its scale to design a wide-schema stress test with distracting tables. | Assuming long cloud workflows, large context, documentation or credentials will be available in the sprint. |
| [BIRD](https://bird-bench.github.io/) and [filtered train subset](https://huggingface.co/datasets/birdsql/bird23-train-filtered) | About 12,751 question/SQL pairs, 95 databases, 33.4 GB for the benchmark. Filtered training release has 6,601 examples from 9,428. Good sources of messy value and join cases. | Downloading the full corpus, fine-tuning or passing gold hints before simple fixtures expose the dominant failures. |
| [LiveSQLBench](https://github.com/bird-bench/livesqlbench) | Database interactions grounded in a knowledge base, varied tasks and validation checks. | Combining different versions, dialects or mutable tasks into one unaudited score. |
| [Distilled SQL test suites](https://github.com/taoyds/test-suite-sql-eval) | Evaluation across multiple database instances for 11 tasks. Motivates testing semantically different queries on counterexamples. | Equating SQL equivalence with a supported, complete customer reply. |
| [WikiSQL](https://github.com/salesforce/WikiSQL) | Archived single-table corpus for checking filters and simple aggregates. | Using single-table accuracy to justify multi-hop answers. |
| [Spider-Syn](https://github.com/ygan/Spider-Syn) | Synonym changes for questions related to Spider. | Treating a synonym as equivalent when it changes a key condition. |
| [Sierra τ-bench](https://github.com/sierra-research/tau-bench) and [τ²-bench](https://github.com/sierra-research/tau2-bench) | Customer service, policy application, tool selection and repeatability. Current τ² work includes Hindi among six language packs for retail, airline and telecom. | Copying conversational actions into a read-only bot. Translate action requests into referral tests. |
| [Action-Based Conversations](https://aclanthology.org/2021.naacl-main.239/) and [ABCD data](https://github.com/asappresearch/abcd) | Over 10,000 human-to-human conversations across 55 intents, many involving conditional procedures. | Treating an agent's workflow as proof that a particular transaction took place. |
| [Schema-Guided Dialogue](https://github.com/google-research-datasets/dstc8-schema-guided-dialogue) and [MultiWOZ](https://github.com/budzianowski/multiwoz) | Service slots, cross-domain continuity and corrections. SGD describes 20,000+ conversations in 20 domains and lists CC BY-SA 4.0. | Assuming an explicit service schema or perfect dialogue-state labels. Keep dataset versions separate. |
| [Bitext customer support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) | 27 intents across ten categories. Useful contrast between an information request and a request to act. Card reports CDLA-Sharing-1.0. | Importing templated replies that may promise a refund or invent customer-specific facts. |
| [PHINC](https://aclanthology.org/2020.wnut-1.7/) | 13,738 Hindi-English social-media sentences with human English translations. Study word order, spelling variation and code mixing. | It supplies no SQL truth and social messages may contain personal data. Design original examples. |
| [Dakshina](https://github.com/google-research-datasets/dakshina) | Native and Latin-script text, human romanizations and parallel material in 12 South Asian languages, CC BY-SA 4.0 per README. | Transliteration can corrupt a literal SKU, name, place or unit. Keep exact spans alongside any normalized candidate. |
| [CRAG](https://github.com/facebookresearch/CRAG) | Retrieval and factuality testing beyond SQL, including questions where time affects truth. | Importing internet knowledge to fill gaps in a business database. |

## PostgreSQL fixtures with different failure modes

| Fixture | A question worth modeling | Why it differs from furniture |
|---|---|---|
| [Pagila](https://github.com/devrimgunduz/pagila) | How many copies at a branch are actually available to rent? | Inventory copies and open rentals are separate. Presence in a catalog is insufficient. Check partitions. PostgreSQL license. |
| [pg_fil](https://github.com/devrimgunduz/pg_fil) | Which rentals overlap a requested interval? Which region can stream a given title at a given time? | Six separate example businesses include stays, streaming, charging, ticketing, micromobility and flight planning. Some rely on newer PostgreSQL features or extensions. The author notes AI-assisted generation. PostgreSQL license. |
| [Postgres Pro demo](https://postgrespro.com/community/demodb) | How many flight legs are on a booking, and which is next? | Bookings, tickets and segments have different grains. The September 2025 international release differs from the older Russia-only fixture. MIT per publisher. |
| [Chinook](https://github.com/lerocha/chinook-database) | How much was invoiced for an album across multiple tracks? | Historical line items and current catalog prices can diverge. Media metadata derives from a real library and sales are generated. Check the included license and avoid redistributing media metadata. |
| [Northwind for PostgreSQL](https://github.com/pthom/northwind_psql) | Which supplier's products shipped after their required date? | Linking orders, products and suppliers exposes date roles and line-level discounts. Check the port's and original database's terms. |
| [Neon samples](https://github.com/neondatabase/postgres-sample-dbs) | Can the same connector discover several differently structured databases in succession? | Convenient alternate distributions may overlap with the fixtures above. A duplicate dump is not another independent business. |

## Sampling and release discipline

1. Treat this list as a reading and test-design catalog. Prefer small original fixtures with a human-computed answer and an independent SQL check. Keep third-party data outside Git.
2. Keep the same database family, every translation, all turns of a session and every trivial rename in the same partition. Across public releases, check ancestry before calling a holdout independent.
3. Freeze questions and acceptable answers before comparing approaches. For partial or noisy labels, report exclusions with reasons and keep an untouched replacement set. Do not discard difficult misses.
4. Report the actual amount of evidence available to the system. If a task needs a document available only to a benchmark oracle, it may be a legitimate referral under Ekam rules.
5. Keep the [practice score](../04-case-audit.md), external SQL tests, synthetic conversations, uptime checks and any official result separate. They have different populations and different ceilings.
