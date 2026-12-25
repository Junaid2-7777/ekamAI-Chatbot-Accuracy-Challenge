# Where the practice questions lose their evidence

**A local diagnostic on the official practice inputs, 25 December 2026.** A search using the current message and the three closest qualified column names missed one selected answer field on **12 of 25 factual turns**. Concatenating the whole user conversation changed which cases failed but recovered no net top-three hits. The search never saw row values. No provider call, remote indexing or cloud model was involved.

This is a field-ranking experiment. It does **not** score answers. Each turn may need several fields, joins, conditions and exceptions. One selected field is a probe, sometimes one of several plausible ways to answer. Finding the probe is far from sufficient. A service might derive an equivalent fact differently. Cases 26–30 require referrals and have no positive target here.

## What we compared

Use the [fingerprinted example JSON](../02-contract.md), [eight-table schema](../03-practice-database.md) and [case audit](../04-case-audit.md). Before ranking, choose one useful target field and one concise human restatement of the desired role for each case. The table below fixes both. A prior reading of the practice answers informed the restatements. They are an optimistic diagnostic of **already understood intent**, never the model's own interpretation or an unbiased baseline.

Each of the 52 candidates is a table and field name with period and underscore replaced by single spaces. Include all labels for the diagnostic, even where the service should never read the underlying data. The labels are local metadata. No customer records are used. Use the [pinned local ONNX encoder and mean pooling](14-local-schema-retrieval.md), encode each string in a batch of one, L2-normalize and compute cosine similarity. Compare all candidates. Rank 1 is best. There were no target ties.

| Input to the field search | First | First 3 | First 5 | First 10 | First 20 | Median position |
|---|---:|---:|---:|---:|---:|---:|
| Current message only | 10 | 13 | 14 | 19 | 20 | 3 |
| All user turns through the present, in order, joined with one space | 9 | 13 | 14 | 18 | 21 | 3 |
| Human-written role from the table | 15 | 21 | 21 | 23 | 24 | 1 |

The current message worked well for literal price, hours, warranty and experience-zone questions. The discount probe `variants.mrp` ranked 31st and actually fell to 41st with the restatement. An abbreviation can conceal the needed reference price. The score of the closest field is a poor guide to whether all operands were retrieved.

## Case-by-case ranking

M is the single message, H is prior user turns plus the message, and R is the human role. The last column is the single-message winner. Original user text stays in the organizer pack.

| Case | Probe field | R input | M | H | R | Winning field for M |
|---:|---|---|---:|---:|---:|---|
| 1 | `variants.sale_price` | current selling price | 1 | 1 | 1 | `variants.sale_price` |
| 2 | `stores.opens_at` | daily store opening time | 1 | 1 | 1 | `stores.opens_at` |
| 3 | `stores.city` | city with a shop | 1 | 1 | 1 | `stores.city` |
| 4 | `stock.qty_available` | units in stock at the requested shop | 9 | 9 | 2 | `variants.sale_price` |
| 5 | `stock.qty_available` | units in stock at other branches | 30 | 18 | 1 | `stores.city` |
| 6 | `variants.sale_price` | lowest selling price | 3 | 3 | 1 | `order_items.unit_price` |
| 7 | `variants.sale_price` | selling price below a limit | 5 | 5 | 1 | `variants.size` |
| 8 | `products.status` | is the product discontinued | 15 | 15 | 1 | `stores.city` |
| 9 | `stock.qty_available` | remaining inventory at this shop | 1 | 1 | 3 | `stock.qty_available` |
| 10 | `orders.status` | current order status | 1 | 1 | 1 | `orders.status` |
| 11 | `order_items.qty` | quantity of each purchased item | 1 | 11 | 3 | `order_items.qty` |
| 12 | `policies.policy_text` | rule for cancellation charges | 42 | 47 | 10 | `orders.payment_mode` |
| 13 | `products.warranty_months` | warranty duration | 1 | 1 | 1 | `products.warranty_months` |
| 14 | `products.material` | what the goods are made from | 2 | 2 | 1 | `products.assembly_included` |
| 15 | `variants.mrp` | list price before discount | 31 | 31 | 41 | `order_items.unit_price` |
| 16 | `stores.has_experience_zone` | shop with an experience zone | 1 | 1 | 1 | `stores.has_experience_zone` |
| 17 | `variants.sale_price` | price of each unit for sale | 2 | 2 | 2 | `order_items.unit_price` |
| 18 | `variants.sale_price` | selling price of each option | 9 | 9 | 1 | `stores.weekly_off` |
| 19 | `variants.colour` | colour of available options | 1 | 1 | 1 | `variants.colour` |
| 20 | `policies.policy_text` | delivery fee rule | 34 | 34 | 13 | `order_items.unit_price` |
| 21 | `orders.delivered_on` | actual delivery date | 6 | 6 | 3 | `orders.order_date` |
| 22 | `products.warranty_months` | warranty duration | 1 | 1 | 1 | `products.warranty_months` |
| 23 | `stock.qty_available` | stock remaining in that city | 7 | 7 | 1 | `products.material` |
| 24 | `stock.qty_available` | stock remaining for the new size at the same location | 8 | 3 | 2 | `variants.size` |
| 25 | `policies.policy_text` | payment installment eligibility terms | 33 | 33 | 9 | `variants.sale_price` |

The four follow-ups are 5, 11, 12 and 24. History moved the desired field from 30 to 18, 1 to 11, 42 to 47 and 8 to 3 respectively. In case 11, inheriting the order reference is essential. Concatenation alone buried the line-quantity field. In case 12, the question changed from contents to cancellation eligibility, requiring policy information in addition to a transaction record. A useful frame preserves the purchase and **changes the requested measure**.

## Does widening the search help?

As a **post hoc** comparison, take the tables represented in each top three, include every field name from those relations, then add columns from any relation disconnected from the others in the declared foreign-key graph. In this fixture the sole isolated relation contains the two policy fields. Measure structural candidate coverage before selecting values. Do not read all columns or bypass permissions.

| Input | Top three fields | Expand to their tables | Mean fields after expansion | Also add isolated relation | Final mean fields |
|---|---:|---:|---:|---:|---:|
| Message | 13/25 | 17/25 | 16.44 | 20/25 | 18.44 |
| History | 13/25 | 17/25 | 15.52 | 20/25 | 17.52 |
| Human role | 21/25 | 22/25 | 13.64 | 25/25 | 15.64 |

The larger sets naturally admit more candidates. Even after expansion, the message-only approach missed cases **4, 5, 18, 23, 24**. Four concern availability. A graph must actively seek the stock measure and its connecting relations. Retaining all 52 structural labels would of course include every probe. On this scale, discarding essential fields to reduce a local ranking workload is a bad trade. The 25/25 diagnostic uses human interpretation and a fixture-specific observation. It is not a runtime result.

## Reproducibility detail that changed the method

I initially embedded all 52 names together and each set of 25 inputs in a single batch. In that run, even **seven identical single-turn texts** had different target positions when some other texts in the batch changed. For example, case 8 moved from 11 to 15. Batch composition, padding and quantized execution can matter. This test does not isolate which cause dominated. Comparing those two batches directly would mix context effects with computation differences.

I reran with one string per invocation, including each field name, and checked that every unchanged input gave an unchanged rank. A second execution reproduced all positions, top choices and target scores rounded to three decimals. The tables above use only the controlled run. [ONNX Runtime's quantization guide](https://onnxruntime.ai/docs/performance/model-optimizations/quantization.html) gives background on quantization choices. The separate synthetic [four-domain experiment](14-local-schema-retrieval.md) explicitly uses fixed per-domain batches and asks a different question.

## Consequences for the build

1. Keep all eligible structural metadata on small databases. Rank to prioritize work. Never equate the first three matches with all relevant sources.
2. Ask for all necessary roles. A discount needs a baseline and effective price. Availability usually needs quantity, eligibility, branch and a variant. A policy question needs its applicable terms as well as transaction facts.
3. Separate conversation edits from role selection and literal resolution. Run the same four follow-up shapes on unrelated businesses with changes in status and units.
4. Reserve a local search for public policy, rule and settings sources, even when they have no declared graph path. An isolated table may also be private or irrelevant. Reachability is never a permission check.
5. Freeze preprocessing, encoder, batching and tie behavior in any comparison. Include a test in which the same question is evaluated alone and alongside unrelated traffic. A candidate's production behavior should not depend on other tenants' text.
