# Related repositories and tools

Public repositories checked 25 December 2026 using GitHub metadata and READMEs. These are reference projects. None is being identified as an entrant. See the [participant search](../06-participant-search.md) for that distinction. Repository availability, authors' claims and an observed license label do not establish quality, current compatibility, permission for a particular dataset or eligibility to copy code. The event requires an original implementation.

The first reading pass should cover [RAT-SQL](https://github.com/microsoft/rat-sql) for relationships, [CHESS](https://github.com/ShayanTalaei/CHESS) for value matching, [TrustSQL](https://github.com/glee4810/TrustSQL) for withholding unsafe answers and [test-suite-sql-eval](https://github.com/taoyds/test-suite-sql-eval) for finding queries that only work by accident. The [benchmark catalog](10-datasets.md) covers data releases separately.

## Product systems and boundaries

| Repository | What it illustrates | Test to carry forward or reason to leave it out |
|---|---|---|
| [Vanna](https://github.com/vanna-ai/vanna) · MIT, archived at review | User-aware SQL access, interactive components and streaming | Compare permissions before and after a follow-up. This event has no user-authentication field, no streaming and no need for a UI. An archived project is a weak runtime dependency. |
| [WrenAI](https://github.com/Canner/WrenAI) · README identifies Apache-2.0 for the core and separate commercial functions | Governed business definitions across data sources | Separate inferred relationships from business semantics supplied by a person. Test the effect of removing an explicit metric definition. The hidden source arrives without a prepared semantic model. |
| [Dataherald](https://github.com/Dataherald/dataherald) · Apache-2.0 | Natural-language relational QA via an API | Compare setup assumptions and how much domain description is needed. No integration or continued maintenance assumption. |
| [DB-GPT](https://github.com/eosphoros-ai/DB-GPT) · MIT | Controlled data workflows, connections, definitions, execution and inspection | Use narrow, inspectable operations in the design. Broader capabilities and workflow orchestration do not earn points on their own. |
| [SQL Chat](https://github.com/sqlchat/sqlchat) · MIT | Conversational SQL client including modification actions | Useful counterexample for scope. The support API must neither expose a general SQL console nor carry out modifications. |
| [LangChain](https://github.com/langchain-ai/langchain) and [LlamaIndex](https://github.com/run-llama/llama_index) · MIT labels | Tool abstraction and retrieval orchestration | Inspect the boundary between data retrieval and model prompts. Do not enable general database tools, automatic row sampling in prompts or external tracing. A direct adapter can be smaller to audit. |
| [SQLCoder](https://github.com/defog-ai/sqlcoder) · Apache-2.0 repository label | Specialized text-to-SQL models and evaluation | A useful alternative baseline under controlled local conditions. Hardware and weights have separate constraints. The named provider for this project remains Adaption. |

## Research implementations to understand independently

| Repository | Mechanism | Discriminating experiment |
|---|---|---|
| [Microsoft RAT-SQL](https://github.com/microsoft/rat-sql) · MIT, archived | Schema relations and value links | Add a bridge whose name has no lexical overlap with the question. Require the precise path. |
| [ServiceNow PICARD](https://github.com/ServiceNow/picard) · Apache-2.0 | Constrain autoregressive SQL parsing incrementally | Compare parse validity with correct answers. Hosted chat access does not imply the ability to intercept token choices. |
| [RESDSQL](https://github.com/RUCKBReasoning/RESDSQL) · MIT | Split schema selection and SQL structure prediction | Supply true table candidates to isolate how much error remains downstream. |
| [DIN-SQL experiments](https://github.com/MohammadrezaPourreza/Few-shot-NL2SQL-with-prompting) · MIT | Classification, decomposition and correction | Break one ambiguous question into operations. Compare a single structured interpretation with an additional critique under the clock. Never reuse prompt examples from the project. |
| [DAIL-SQL](https://github.com/BeachWang/DAIL-SQL) · Apache-2.0 | Demonstration selection under a token budget | Test one small invented, schema-free example per operation against no examples. Keep real practice and test questions out of prompts. |
| [CHESS](https://github.com/ShayanTalaei/CHESS) · Apache-2.0 | Value retrieval, schema selection, candidate synthesis and checking | Separate value-recall failure from an invalid join. Its offline data processing cannot be transplanted to a connection with a 60-second deadline and a retention ban. |
| [MAC-SQL](https://github.com/wbbeyourself/MAC-SQL) · no standardized license detected in repository metadata | Selection, decomposition and refinement as distinct tasks | Check whether separating the tasks removes errors before paying for several inference calls. A local validator can serve the refinement role for many failures. |
| [AmbiQT](https://github.com/testzer0/AmbiQT) · MIT and [AmbiSQL](https://github.com/JustinzjDing/AmbiSQL) · Apache-2.0 | Competing interpretations and interaction | Give the same ambiguous location name two valid join paths. Check whether differences in the results survive validation. |
| [PRACTIQ](https://github.com/amazon-science/conversational-ambiguous-unanswerable-text2sql) and [TriageSQL](https://github.com/yszh8/TriageSQL) | Distinguish ambiguous intent, missing data and an answerable request | Evaluate the reason for abstention independently of the final binary flag. Neither benchmark defines Ekam's payoff. |
| [TrustSQL](https://github.com/glee4810/TrustSQL) · CC BY 4.0 label | Feasibility and penalty-based reliability testing | Compare against always-referring and always-answering. Restrict attention to public non-sensitive subsets and original fixtures. |
| [Distilled test suites](https://github.com/taoyds/test-suite-sql-eval) · Apache-2.0 and [Dr.Spider](https://github.com/awslabs/diagnostic-robustness-text-to-sql) | Denotation tests and controlled perturbations | Mutate rows, order, qualifiers, keys and wording. Preserve reference intent in one family and flip it intentionally in another. |

## Candidate implementation libraries

These are ordinary libraries and infrastructure options for evaluation. Prefer the minimum set whose behavior can be explained live. Verify locked versions, licenses, notices and service terms before shipping. Reference links point to upstream projects. No dependency was added to the application.

| Component | Choices reviewed | Recommendation and check |
|---|---|---|
| HTTP and data types | [FastAPI](https://github.com/fastapi/fastapi), [Pydantic](https://github.com/pydantic/pydantic) · MIT | Use strict output types, no extra fields, explicit encoding and a final length check. Validate that a string value for a boolean fails locally. |
| PostgreSQL adapter | [Psycopg 3](https://github.com/psycopg/psycopg) · LGPL-3.0 metadata, [asyncpg](https://github.com/MagicStack/asyncpg) · Apache-2.0, [SQLAlchemy](https://github.com/sqlalchemy/sqlalchemy) · MIT | Pick one driver. Psycopg's identifier composition and async pooling fit a typed local compiler. SQLAlchemy Core is an alternative if already familiar. Rehearse pool exhaustion and connection cleanup. |
| SQL inspection | [libpg_query](https://github.com/pganalyze/libpg_query) · BSD-3-Clause, [pglast](https://github.com/lelit/pglast) · GPL v3 or later per README, [SQLGlot](https://github.com/tobymao/sqlglot) · MIT | PostgreSQL parse trees can help inspect generated statements in tests. A cross-dialect parser can disagree with the deployed database. Never use successful parsing as an authorization decision. Prefer generating from constrained operations. |
| Provider | [Adaption Python SDK](https://github.com/adaptionlabs/adaption-python) · Apache-2.0, [HTTPX](https://www.python-httpx.org/advanced/timeouts/) | Choose the official async adapter or a small direct HTTP client after testing strict output. Keep one client with a total time budget and explicit retry policy. See [the provider review](../07-adaption-labs.md). |
| Lexical matching | [RapidFuzz](https://github.com/rapidfuzz/RapidFuzz) · MIT | Only score bounded candidates after normalization. Compare the two highest matches. Do not rewrite exact order IDs or version numbers. |
| Multilingual matching | [IndicXlit](https://github.com/AI4Bharat/IndicXlit), [IndicTrans2](https://github.com/AI4Bharat/IndicTrans2) · MIT repository labels | Transliteration and translation are different. Consider only after analyzing native-script failures. Retain quantities, proper nouns and polarity. Check model licenses and startup size separately. |
| Local embeddings | [Sentence Transformers](https://github.com/huggingface/sentence-transformers) · Apache-2.0, [multilingual E5 small](https://huggingface.co/intfloat/multilingual-e5-small) · MIT model card | The model card describes 384-dimensional output and 512-token truncation. If testing locally, compare short semantic role labels against lexical matching. Avoid persistent scoring data indexes. |
| Database extensions | [pgvector](https://github.com/pgvector/pgvector), [pg_trgm](https://www.postgresql.org/docs/18/pgtrgm.html) | Optional when already provisioned and permitted. A read-only connection cannot be assumed to support extension installation or new indexes. The default path must work without either. |
| Regression and load | [Hypothesis](https://github.com/HypothesisWorks/hypothesis), [Locust](https://github.com/locustio/locust) | Generate structure-preserving tests and controlled concurrency on owned fixtures. Do not run load experiments against the organizer, model provider or other entrants. |

## How to read the license labels

Labels are metadata from GitHub or explicit upstream README statements where marked. `NOASSERTION` or a missing standardized identifier means manual review is needed. A package, sample database, annotation set, fine-tuned weights and hosted service can all use different terms. An open-source repository still cannot be copied as an entry under the [event's rules](../01-event.md). Keep upstream studies as links and write the solution independently.
