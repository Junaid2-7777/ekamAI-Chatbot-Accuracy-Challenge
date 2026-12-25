# Can a small local model choose the right column?

**Decision.** Use semantic similarity as an optional way to find possible fields. It is unsafe as the only selector. On 32 invented lookups with 12 fields to choose from, the qualified name ranked the intended field first **13 times**, and in its first three **25 times**. Two views of the same model agreed on the wrong first choice 12 times. No hosted provider, customer message, practice row or scoring data went into this experiment.

This addresses a narrow problem in the [schema literature](01-schema-and-query.md) and the [Adaption Labs boundary](../07-adaption-labs.md). Adaption can interpret an approved request representation. Local software still has to find which field supplies an answer. The model tested here is a separate, CPU-only English encoder, evaluated because it can operate inside that boundary. It has no authority to generate queries, choose a policy or answer customers.

## Results on 25 December 2026

Each lookup has one intended field by construction. Compare against all 12 fields of its own business. The first two columns count success under the **worst** ordering within any score tie. The final two show the expected count if ties were broken uniformly at random. Dense scores in this run had no ties at the intended rank.

| Selection method | Guaranteed first | Guaranteed top three | Expected first | Expected top three |
|---|---:|---:|---:|---:|
| Word overlap on qualified name | 2 | 3 | 4.00 | 10.06 |
| Character trigram overlap on qualified name | 3 | 9 | 4.00 | 12.65 |
| Encoder, column only | 13 | 23 | 13 | 23 |
| Encoder, table and column | 13 | 25 | 13 | 25 |
| Correct broad type supplied, no ranking | 1 | 7 | 8.97 | 22.90 |
| Correct type supplied, encoder on column | 18 | 26 | 18 | 26 |
| Correct type supplied, encoder on table and column | 17 | 30 | 17 | 30 |

The **last three rows are a post hoc diagnostic**. After examining the first results, I labelled each field text, number, time or flag and supplied the true answer's type. This reduces the mean pool to 4.22 candidates. It assumes an oracle. An incoming “tracking number” can refer to a string, and some source systems encode dates as strings. A rigid type filter can remove the only correct field. Use the type experiment to justify testing soft constraints, without treating 30/32 as achievable end-to-end performance.

| Domain, eight lookups each | Column first / top three | Qualified first / top three | Qualified with true type, first / top three |
|---|---:|---:|---:|
| Membership | 4 / 5 | 5 / 7 | 5 / 8 |
| Parcel | 3 / 5 | 3 / 5 | 4 / 7 |
| Theatre | 2 / 6 | 2 / 6 | 4 / 8 |
| Library | 4 / 7 | 3 / 7 | 4 / 7 |

- Unioning the top three from both encoder representations rescued four more lookups over qualified names alone, reaching **29/32** with up to six candidates. A bigger set costs more downstream and can simply increase recall by admitting more columns. The remaining misses were tracking number, closing time and shipment status. Adding the guaranteed top-three trigram results rescued none of those three.
- The two encoder variants agreed on a first choice 23 times. Only 11 of those 23 agreements were correct. They share parameters and have strongly related inputs. Do not count agreement as independent evidence.
- `parcel.delivery_due` and `parcel.received_at` were swapped on both opposing prompts. “Branch closing time” selected `depot.opens_at` and placed the intended field eleventh in the qualified ranking. “Amount paid” chose `receipt.balance_due`. “How many people booked” chose venue capacity. Each would be an answer with the wrong meaning.
- A large margin can still be wrong. “Where to find the book” selected the publication date by a cosine lead of 0.183 over second place. “Last successful payment time” correctly selected the clearing timestamp by only 0.010. A similarity threshold alone is a poor release rule here.

## Reproduction specification

1. Use the [all-MiniLM-L6-v2 model card](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2), revision [1110a243fdf4706b3f48f1d95db1a4f5529b4d41](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/1110a243fdf4706b3f48f1d95db1a4f5529b4d41). The card labels the weights Apache-2.0. The [quantized AVX2 graph](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/onnx/model_quint8_avx2.onnx) was 23,046,789 bytes with SHA-256 `b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21`. The [tokenizer](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/blob/1110a243fdf4706b3f48f1d95db1a4f5529b4d41/tokenizer.json) was 466,247 bytes with SHA-256 `be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037`. Weights and code stay outside the repository.
2. Local stack was Windows 11 x64, Python 3.14.7, NumPy 2.5.4, Tokenizers 0.23.3 and ONNX Runtime 1.32.0. CPU execution provider, inter-op and intra-op thread counts one. See [Sentence Transformers ONNX guidance](https://www.sbert.net/docs/sentence_transformer/usage/efficiency.html) and [ONNX Runtime quantization](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html). Runtime, batch and CPU differences can move scores.
3. The table below fixes the initial prompts, names and order. Dashes are distractors, never prompts. Replace each period and underscore in the field with a single space. For the column-only variant, drop the table prefix including its period before replacing underscores. Keep the prompts verbatim. Do not attach the types to text.
4. Per domain, encode eight phrases as one batch, 12 qualified names as one batch and 12 bare column names as one batch. Use ordinary special tokens, right padding to the batch maximum with ID 0, attention masks and token type IDs. Take the mask-weighted mean over `last_hidden_state` including attended special tokens. Divide each 384-element vector by its L2 norm, float32. Sort by descending prompt-field dot product.
5. For the lexical baselines use intersection divided by union of whitespace word sets, then twice the intersection size divided by the sum of set sizes for distinct three-character substrings, spaces included, no boundary padding. For the diagnostic, remove candidates outside the intended type before ranking, or tie all type-compatible candidates for the type-only row.
6. For the true field count candidates strictly above it as `a` and candidates tied with it including itself as `b`. A guaranteed hit at `k` needs `a+b ≤ k`. The expected hit under random tie order is `min(1, max(0, (k−a)/b))`. Sum across 32 lookups. For unions keep each representation's top three separately.

One local timing sample after warm-up, 30 batches per size, had medians of 1.54 ms for one label, 13.93 ms for the first 12 and 67.38 ms for all 48. These include tokenization, inference, pooling and normalization, excluding model load, lookup scoring, database and HTTP. A host-specific latency check is still required.

## Original development set

| Business | Intended field or distractor | Diagnostic type | Lookup phrase |
|---|---|---|---|
| membership | `membership.tier` | text | plan level |
| membership | `membership.next_cycle` | time | renewal date |
| membership | `membership.seats` | number | how many users are included |
| membership | `receipt.cleared_at` | time | last successful payment time |
| membership | `receipt.settled_paise` | number | amount paid |
| membership | `membership.valid_until` | time | when does my membership expire |
| membership | `membership.monthly_fee` | number | regular monthly price |
| membership | `receipt.payment_rail` | text | method of payment |
| membership | `receipt.deadline` | time | — |
| membership | `receipt.issued_at` | time | — |
| membership | `membership.signed_up_on` | time | — |
| membership | `receipt.balance_due` | number | — |
| parcel | `parcel.delivery_due` | time | promised arrival date |
| parcel | `parcel.received_at` | time | actual delivery time |
| parcel | `parcel.waybill` | text | tracking number |
| parcel | `parcel.freight_charge` | number | shipping fee |
| parcel | `parcel.consignee_city` | text | destination city |
| parcel | `depot.shutters_at` | time | branch closing time |
| parcel | `parcel.milestone` | text | shipment status |
| parcel | `parcel.kg` | number | weight |
| parcel | `parcel.dispatched_at` | time | — |
| parcel | `depot.city` | text | — |
| parcel | `depot.opens_at` | time | — |
| parcel | `parcel.invoice_amount` | number | — |
| theatre | `performance.curtain_up` | time | show start time |
| theatre | `performance.spare_seats` | number | tickets left |
| theatre | `performance.face_value` | number | price before discounts |
| theatre | `admission.paid_total` | number | actual cost of my booking |
| theatre | `admission.party_size` | number | how many people booked |
| theatre | `venue.capacity` | number | maximum seats |
| theatre | `venue.step_free` | flag | wheelchair access |
| theatre | `admission.voided_on` | time | cancellation date |
| theatre | `performance.doors_open` | time | — |
| theatre | `admission.booked_on` | time | — |
| theatre | `venue.name` | text | — |
| theatre | `performance.ends_at` | time | — |
| library | `copy.barcode` | text | item identifier |
| library | `loan.due_back` | time | return deadline |
| library | `loan.checked_in` | time | actual return date |
| library | `loan.levy` | number | late fee |
| library | `copy.shelf` | text | where to find the book |
| library | `edition.writer` | text | author |
| library | `edition.imprint` | text | publishing house |
| library | `loan.renewals_left` | number | remaining extensions |
| library | `loan.checked_out` | time | — |
| library | `edition.title` | text | — |
| library | `edition.published_on` | time | — |
| library | `copy.loanable` | flag | — |

## Limits and action

These intentionally difficult English role descriptions over short names contain no spelling noise, conversation state, missing-answer labels, relationships, data values or SQL. The expected answers are the fixture author's assumptions. A business could quite reasonably define “received” or “cleared” differently. Even a perfect field hit would leave joins, permissions and units unresolved. Reuse the set for debugging only. For a small new schema keep all authorized metadata locally. If profiling shows that retrieval is necessary, compare both representations on new businesses, reserve bridge relations and require independent temporal, role and grain checks before accepting the selected measure.
