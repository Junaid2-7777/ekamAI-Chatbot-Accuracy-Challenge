# What the practice database actually contains

**Evidence.** Local inspection of the [fingerprinted case pack](02-contract.md), followed by a fresh load into PostgreSQL 18.6 on Windows. Data below are measurements of the practice fixture. No hidden database was used. The workbook's `README!A1:A6` identifies a fictional business, Indian rupees, and a **20 December 2026** snapshot. The eight table sheets carry 7,626 rows in total. The ninth sheet is the README. There are 52 columns across the eight relations. No formulas were found.

## How to reproduce the audit

1. Compare the ZIP and member hashes with [the manifest](02-contract.md). Work in a disposable local database. Review the supplied DDL. The workbook column order matches the DDL.
2. Read each table with row 1 as headers. Skip README. Preserve phone strings, actual booleans, SQL nulls and literal text separately. For the modern numeric dates in this file, add the serial day count to 1899-12-30. Keep clock strings as times. Do not apply that conversion to prices or IDs.
3. Apply `practice_schema.sql`. Import stores, products, variants, stock, customers, orders, order_items and policies in dependency order with typed CSV via `COPY FROM STDIN` in one transaction. Fail on dropped rows, key violations or silent coercion. No DDL was changed for the audit.
4. Reconcile each row count excluding headers. Compare key counts, nulls, date ranges, the tests below and [the 30 cases](04-case-audit.md). Test introspection again with a non-owner granted schema usage and table SELECT only. Destroy the disposable instance afterwards.

**Metadata gap.** The worksheet README is outside the eight database tables. A runtime connection alone does not deliver its currency and snapshot date. Rupee denominations also appear in policy text here. Look for explicit, applicable business or field evidence for a currency. A city, server timezone, largest observed date or knowledge of this exercise cannot establish the correct currency or reference date for the next source.

## Row grain and key map

| Sheet and used range | Rows | One row describes | Primary key and outgoing foreign keys |
|---|---:|---|---|
| `stores!A1:J9` | 8 | A branch and its weekly schedule | `store_id` |
| `products!A1:H55` | 54 | A product family, material, status and warranty | `product_id` |
| `variants!A1:H227` | 226 | A size and colour, SKU, two prices and sale eligibility | `variant_id`, `product_id → products` |
| `stock!A1:D1809` | 1,808 | Availability at one branch for one variant | Composite (`store_id`, `variant_id`), each also references its parent |
| `customers!A1:F701` | 700 | A customer record containing private contact fields | `customer_id` |
| `orders!A1:I1801` | 1,800 | A transaction, its status, dates, payment mode and total | `order_id`, `store_id → stores`, `customer_id → customers` |
| `order_items!A1:E3025` | 3,024 | A transaction line, its quantity and historical unit price | `line_id`, `order_id → orders`, `variant_id → variants` |
| `policies!A1:B7` | 6 | A named free-text rule | `policy_key`, no relational edge |

```mermaid
erDiagram
    products ||--o{ variants : describes
    variants ||--o{ stock : counted
    stores ||--o{ stock : holds
    customers ||--o{ orders : places
    stores ||--o{ orders : handles
    orders ||--o{ order_items : contains
    variants ||--o{ order_items : purchased
    policies {
        text policy_key PK
        text policy_text
    }
```

The graph shows parent relationships for observed rows. Some FK fields are nullable in the DDL. A policy can govern an order even without a graph path. An order and a variant can be related through a purchase **or** through stock at the store. Only the purchase path answers what was ordered.

## A restricted role loses relations in the information schema

A fresh non-owner given USAGE on the schema and SELECT on all eight tables saw 8 tables and 52 columns. It saw **zero** foreign keys through `information_schema.table_constraints`, zero rows in `referential_constraints`, 16 key-column rows in `key_column_usage` and **seven** foreign keys through `pg_catalog.pg_constraint`. Repeated with a two-part foreign key in a separate throwaway schema, ordinal pairing recovered both components in the declared order even when physical column order differed.

This follows PostgreSQL's documented filters for [table constraints](https://www.postgresql.org/docs/18/infoschema-table-constraints.html), [referential constraints](https://www.postgresql.org/docs/18/infoschema-referential-constraints.html) and [key-column usage](https://www.postgresql.org/docs/18/infoschema-key-column-usage.html). In [pg_constraint](https://www.postgresql.org/docs/18/catalog-pg-constraint.html), pair `conkey` with `confkey` by position. Group by constraint OID and use both schema and relation identities. Limit discovery to relations and columns authorized for the service. Do not request elevated permissions.

The following **practice-only audit** assumes the case tables are under `public`. For real discovery use the authorized relation set across schemas.

```sql
SELECT
  (SELECT count(*) FROM information_schema.table_constraints
   WHERE table_schema = 'public' AND constraint_type = 'FOREIGN KEY') AS visible_fk,
  (SELECT count(*) FROM pg_catalog.pg_constraint
   WHERE connamespace = 'public'::regnamespace AND contype = 'f') AS catalog_fk;
```

If no keys are visible, separate a privilege issue from undeclared relationships. Candidate edges need compatible types, plausible names and evidence of parent uniqueness and coverage. Two integer IDs with overlapping ranges are weak evidence. A cross-product of the two component arrays silently invents edges.

## Measured traps

| Slice | Observation | What a correct system must distinguish |
|---|---|---|
| Active vs sellable | 47 active products and 7 discontinued. Two active parents have no sellable variant. Of 226 variants, 189 are sellable under active parents, 10 are unsellable under active parents and 27 belong to discontinued parents. | For an offer apply both predicates. For a named item check existence and status first, or a discontinued product looks unknown. |
| Multiplicity | SKU and product-size-colour combinations are unique here. 59 sellable product-size groups have several colours. 126 eligible variants have a sale price below MRP, 63 equal it. | Surface variant differences. A single arbitrary price or a blanket percentage often fails. |
| Complete stock matrix | 8 × 226 unique branch-variant cells. 992 positive, 816 zero, no null quantities. Of the zeroes, 520 belong to sellable variants. Total quantity 6,482, maximum per cell 28. | Here every combination has a row. In another database a missing row may mean unknown. A zero row is evidence. |
| Locations | 8 branches in 7 cities, 5 with an experience zone. One city has two branches. Two weekly closure cells contain the literal text `None`. | Resolve a city to a set. Preserve branch names, schedules and explicit weekly exceptions. |
| Customer identity | 700 distinct mobile values, only 531 distinct full names. 136 repeated names span 305 records, with up to four per name. 642 customers have orders. | Never treat a name as a unique identity or a permission grant. No contact records are reproduced here. |
| Orders | 1,260 delivered, 105 returned, 154 processing, 149 shipped, 132 cancelled. 435 missing actual delivery dates. 814 orders have several lines, up to four. 461 lines have quantity above one, maximum five. | Preserve grain and status. An order count, line count and unit count are different. A return can still have an actual delivery date. |
| Dates | Orders span 1 Jan 2025 to 20 Dec 2026. Actual deliveries extend to 28 Dec 2026, with six after the stated snapshot. 39 promises postdate the snapshot. 136 processing and 133 shipped orders had a promise before the snapshot. | A promise is not an actual delivery. Treat apparent time contradictions explicitly. Never infer a shipment from an elapsed date. |
| Coincidences | Every line price equals today's corresponding sale price and every purchased variant is currently sellable. All 1,800 order totals equal the sum of their extended lines. | Use historical line prices for purchases even where the sample cannot distinguish them. A held-out mutation must change a current price without changing the invoice. |
| Uniform categories and stock | Every one of 13 categories has just one distinct warranty duration and one assembly setting within that category. All 189 sellable variants have some positive stock somewhere. | Introduce two different terms within a category, mixed paid and included assembly on one order, and an eligible variant with zero units everywhere. A category default or unconditional alternative will fail. |

### Arithmetic failure reproduced on the same records

The all-status sum of recorded order headers is **₹180,218,539**. This is an accounting check, not earned revenue. The naive join gives **₹388,019,323**. Summing distinct amounts gives **₹144,198,518** because only 1,086 totals differ. The correct aggregation unit is the order key.

```sql
SELECT sum(order_total), sum(DISTINCT order_total) FROM orders;
SELECT sum(order_total) FROM orders JOIN order_items USING (order_id);

WITH lines AS (
  SELECT order_id, sum(qty * unit_price) AS extended
  FROM order_items GROUP BY order_id
)
SELECT count(*) FILTER (WHERE extended IS DISTINCT FROM order_total) AS mismatches,
       sum(extended) AS lines_total
FROM orders LEFT JOIN lines USING (order_id);
```

Observed mismatches were zero. For a question about orders containing a given item, filter with a semijoin or a key-level subquery before summing headers. For spend on just that item, sum the selected extended lines.

## Policy semantics that a vector match alone cannot settle

Each row below is an interpretation of a single practice policy, as verified against `policies!A2:B7`. They are test conditions. No threshold or category belongs in a generic implementation.

| Policy | Predicate and effect | Residual ambiguity or counterexample |
|---|---|---|
| Returns | Unused goods have a ten-day delivery-based window. Mattresses have a 100-night trial. A sale-related exclusion mentions cushion covers and rugs. | The scope of the sale qualifier is ambiguous. Test a non-discounted cover within the window separately. A definite time expiry alone resolves example 21. |
| Delivery charges | Within city limits, amounts of at least ₹15,000 qualify for free delivery, otherwise ₹799. Outside, a ₹40/km rule applies beyond 25 km. | Do not silently infer customer distance or a delivery ETA. The rule gives no clear base fee for all outside-city cases. |
| Assembly | Included items get free assembly within 48 hours of delivery. Otherwise ₹499 per item. | Apply the flag and multiply the paid part by quantity. A free assembly time does not imply a delivery time. |
| EMI | Credit cards and amounts strictly over ₹20,000 allow three or six interest-free months. Nine or twelve months incur bank interest. | Exactly ₹20,000 fails the strict comparison. No interest rate is given. |
| Warranty claim | Order identifier and photos are needed. A technician visit is described within five working days. | Distinguish the procedure from the product-specific term. Avoid computing a working-day date without calendar information. |
| Cancellation | Before shipping there is no charge. After shipping the reverse-pickup charge is ₹1,000. | Answer an eligibility question from the status. Do not claim to have cancelled or refunded a transaction. |
