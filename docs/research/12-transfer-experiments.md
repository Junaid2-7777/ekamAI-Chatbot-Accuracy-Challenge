# Four experiments on unfamiliar PostgreSQL data

**Observed locally, 25 December 2026.** All four used PostgreSQL 18.6 and original fictional rows. The question was whether plausible implementations give materially different answers, even when every query succeeds. These are database tests. They establish neither a hidden industry nor a chatbot score.

Use an empty disposable local database you control. The first three blocks create temporary tables and roll back. In the fourth, two independent connections need one shared test table. Never run the setup or mutations against a scoring source. For the implementation implications see [PostgreSQL and service reliability](11-postgres-and-operations.md).

## 1. Four different answers to the same payment question

A subscription desk identifies memberships by **both** branch and reference. In this fixture amounts are in paise, 100 to a rupee. The task is to find the latest successful payment on East A07. A later due date and a later payment are distinct. This exercise follows the [ComWise payment demo](06-video-transcripts.md) and changes the structure and data.

```sql
BEGIN;
SET LOCAL TIME ZONE 'UTC';
CREATE TEMP TABLE memberships (
  branch text, ref text, seats int, renewal date, current_paise int,
  PRIMARY KEY (branch, ref)
);
CREATE TEMP TABLE bills (
  bill int PRIMARY KEY, branch text, ref text, due date,
  paid_at timestamptz, paid_paise int, state text,
  FOREIGN KEY (branch, ref) REFERENCES memberships(branch, ref)
);
INSERT INTO memberships VALUES
  ('East','A07',4,'2027-02-01',120000),
  ('West','A07',4,'2027-03-01', 99000);
INSERT INTO bills VALUES
  (1,'East','A07','2026-12-18','2026-12-15 05:00+00', 85000,'paid'),
  (2,'East','A07','2026-12-16','2026-12-16 07:00+00', 89125,'paid'),
  (3,'East','A07','2027-01-18',NULL, NULL,'pending'),
  (4,'West','A07','2026-12-17','2026-12-17 07:00+00',140000,'paid');
SELECT count(*) AS loose, count(*) FILTER (WHERE b.branch=m.branch) AS scoped
FROM memberships m JOIN bills b USING(ref) WHERE m.branch='East';
SELECT b.bill, b.paid_at, b.paid_paise / 100.0 AS paid_inr, m.seats
FROM memberships m JOIN bills b USING(branch,ref)
WHERE m.branch='East' AND m.ref='A07' AND b.state='paid'
  AND b.paid_at IS NOT NULL
ORDER BY b.paid_at DESC FETCH FIRST 1 ROW WITH TIES;
SELECT
 (SELECT bill FROM bills WHERE branch='East' AND state='paid'
  ORDER BY due DESC LIMIT 1) AS wrong_clock,
 (SELECT bill FROM bills WHERE branch='East'
  ORDER BY paid_at DESC LIMIT 1) AS missing_state,
 (SELECT bill FROM bills WHERE ref='A07' AND state='paid'
  ORDER BY paid_at DESC LIMIT 1) AS missing_key;
UPDATE memberships SET seats=7, current_paise=155000 WHERE branch='East';
SELECT m.branch, m.seats, m.current_paise, b.paid_paise
FROM memberships m JOIN bills b USING(branch,ref)
WHERE b.bill IN (2,4) ORDER BY m.branch;
ROLLBACK;
```

| Selection | Actual bill | What the customer would hear |
|---|---:|---|
| East A07 by latest successful payment time | 2 | ₹891.25 at 07:00 UTC on 16 December 2026 |
| Latest due date among paid bills | 1 | ₹850 from a different payment |
| Descending payment timestamp, pending row included | 3 | A pending invoice with no paid amount. Null sorted first. |
| Completed payment with only the local reference | 4 | West's ₹1,400. Also a disclosure across accounts. |

Joining on `ref` gave four rows for East. The correct pair of keys gave three. Changing East to seven seats and ₹1,550 current price left bill 2 at 89,125 paise. West still had four seats. Both accounts started with four seats, so a single number match before the mutation was especially weak evidence. The verifier must track the actual entity, unit and event time. A reference without a branch here is unresolved.

To test the customer service, commit the change from a separate **fixture owner** after one request and ask a new question in the same conversation. The seat response must change from four to seven while the historic payment stays fixed. That end-to-end test is still to be built.

## 2. The cheapest available sailing depends on a local day, capacity and ties

The fixture sells tickets per person, one departure per group. Its business day runs midnight to midnight in Asia/Kolkata. Two seats are needed for 7 January. An independent eligibility rule requires a lead time of at least 24 hours.

```sql
BEGIN;
SET LOCAL TIME ZONE 'UTC';
CREATE TEMP TABLE sailings (
  route text, trip int PRIMARY KEY, starts timestamptz, fare numeric(8,2),
  seats int, cancelled boolean
);
INSERT INTO sailings VALUES
  ('D',1,'2027-01-06 18:29+00', 50,4,false),
  ('D',2,'2027-01-06 18:30+00',100,2,false),
  ('D',3,'2027-01-07 05:00+00',100,3,false),
  ('D',4,'2027-01-07 06:00+00', 80,1,false),
  ('D',5,'2027-01-07 07:00+00', 90,4,true),
  ('D',6,'2027-01-07 18:30+00', 65,4,false);
WITH ranked AS (
  SELECT trip, starts AT TIME ZONE 'Asia/Kolkata' AS local_departure, fare,
         dense_rank() OVER (ORDER BY fare) AS tier
  FROM sailings
  WHERE route='D' AND NOT cancelled AND seats>=2
    AND starts >= '2027-01-07 00:00 Asia/Kolkata'::timestamptz
    AND starts <  '2027-01-08 00:00 Asia/Kolkata'::timestamptz
)
SELECT trip,local_departure,fare*2 AS party_total
FROM ranked WHERE tier=1 ORDER BY local_departure, trip;
SELECT trip, starts - '2027-01-05 18:30+00'::timestamptz AS lead,
       starts - '2027-01-05 18:30+00'::timestamptz >= interval '24 hours' AS eligible
FROM sailings WHERE trip IN (1,2) ORDER BY trip;
SELECT trip AS utc_mistake FROM sailings
WHERE route='D' AND NOT cancelled AND seats>=2 AND starts::date='2027-01-07'
ORDER BY fare LIMIT 1;
ROLLBACK;
```

**Observed.** Both trip 2 at local midnight and trip 3 at 10:30 cost 200 for the party. They are tied for cheapest. Trip 4 fails capacity. Trip 5 is cancelled. The naive UTC date cast picked trip 6, which departs on the following local day. Trip 1 is a minute before the requested day. For the separate lead-time check, trip 1 had 23:59 and failed. Trip 2 had exactly one day and passed.

**Falsification tests.** Reverse the physical load order. Both winners must remain. Increase the group to three and trip 3 should be the only winner at 300. Ask a separate question about the schedule, where a departure with one available seat can still be listed. A passenger constraint left over from a new topic will give the wrong list.

## 3. Three different meanings collapse to the same zero

A network of testing centres publishes partial slot counts. There is no rule equating an absent offering with zero. The first query asks about test T in each centre. The second asks for the total number of available slots over all offerings in E.

```sql
BEGIN;
CREATE TEMP TABLE labs (lab text PRIMARY KEY);
CREATE TEMP TABLE tests (lab text REFERENCES labs, code text, slots int,
  PRIMARY KEY(lab,code));
INSERT INTO labs VALUES ('A'), ('B'), ('C'), ('D'), ('E');
INSERT INTO tests VALUES
 ('A','T',0), ('B','T',NULL), ('C','U',9), ('D','T',2), ('E','T',1), ('E','U',NULL);
SELECT l.lab, count(*) AS outer_rows, count(t.code) AS found,
       count(t.slots) AS known, sum(t.slots) AS available,
       coalesce(sum(t.slots),0) AS naive
FROM labs l LEFT JOIN tests t ON t.lab=l.lab AND t.code='T'
GROUP BY l.lab ORDER BY l.lab;
SELECT lab,count(*) AS rows_found,count(slots) AS known,sum(slots) AS subtotal
FROM tests WHERE lab='E' GROUP BY lab;
ROLLBACK;
```

| Centre | Outer rows | Matching T | Known count | Sum | Naive result | Defensible claim |
|---|---:|---:|---:|---|---:|---|
| A | 1 | 1 | 1 | 0 | 0 | Explicit zero |
| B | 1 | 1 | 0 | null | 0 | Test listed, remaining count unknown |
| C | 1 | 0 | 0 | null | 0 | No record for T here. Nine is for U only. |
| D | 1 | 1 | 1 | 2 | 2 | Two |
| E | 1 | 1 | 1 | 1 | 1 | One for T |

E had two offerings and only one known count. PostgreSQL returned a subtotal of one for the second query. Claiming exactly one slot across all offerings would misrepresent an incomplete measure. Check the count of known values against the eligible population. A policy that explicitly makes omissions meaningful could change the inference. A convenient null replacement cannot supply such a policy.

## 4. A count that was never true in the database

This test used two `psql` connections with a deterministic barrier after the first read. Each run began with one shared row, ID 1, capacity 10 and eight seats taken. Total free seats started at two. Writer B then changed both fields together to 20 and 15, leaving five free.

| Order | Reader A | Writer B |
|---|---|---|
| 1 | Idle | Create `synthetic_state(id int primary key, capacity int, taken int)` and insert `(1,10,8)`. Commit. On a repeat reset the row instead. |
| 2 | Start a read-only transaction with the test isolation level. Read `capacity` for ID 1 and wait for that result. | Idle |
| 3 | Leave the transaction open for this controlled interleaving only. | `UPDATE synthetic_state SET capacity=20,taken=15 WHERE id=1` and commit. |
| 4 | Read `taken` for ID 1. Subtract from the earlier capacity and commit. | Idle |
| 5 | Start a fresh read-only transaction and select `capacity-taken` together for ID 1. Commit. | Remove the synthetic table when both runs are complete. |

| Reader isolation | First capacity | Second taken | Computed available | Fresh following turn |
|---|---:|---:|---:|---:|
| READ COMMITTED | 10 | 15 | **−5** | 5 |
| REPEATABLE READ | 10 | 8 | **2** | 5 |

The negative figure never existed as a row state. Every input was real. Clamping to zero would produce a second false answer. Prefer computing the difference in one statement. Where several dependent statements are necessary, use one short, consistent snapshot and open a fresh one next turn. [PostgreSQL's isolation documentation](https://www.postgresql.org/docs/18/transaction-iso.html) explains the difference. Avoid a transaction spanning user think time or a hosted model call.

## Cross-session check for the sailing experiment

The temporary tables above are session-local. An API connection pool cannot see tables created in the fixture loader's temporary namespace. The billing unit and business timezone in experiment 2 are also part of the problem description, absent from its original DDL. Passing those assumptions to a chatbot through its test harness would overstate its ability to discover them.

I repeated the purchase calculation using a committed, ordinary copy of `sailings` and a separate `terms(route, timezone, basis)` table populated with D, Asia/Kolkata and per passenger. A separate non-owner login received schema usage and SELECT on those two tables. The grant listing showed SELECT only and an attempted no-op update was denied. The following projection ran in a fresh, read-only repeatable-read transaction on each test. Its constants represent the requested route, local day and group size in this synthetic experiment.

```sql
WITH choices AS (
  SELECT trip, starts AT TIME ZONE t.timezone AS dep, fare * 2 AS total,
         dense_rank() OVER (ORDER BY fare) AS rk
  FROM rehearsal.sailings s JOIN rehearsal.terms t USING (route)
  WHERE s.route='D' AND NOT s.cancelled AND s.seats>=2
    AND t.basis='per passenger'
    AND (s.starts AT TIME ZONE t.timezone)::date='2027-01-07'
)
SELECT trip, dep, total FROM choices WHERE rk=1 ORDER BY dep, trip;
```

| Change committed by the separate fixture owner | Result from the restricted login | Implication |
|---|---|---|
| Initial data and terms | Trips 2 and 3 at 200 each for the group | Tied local-day choices survive an independent connection. |
| Seats on trip 2 reduced to one | Only trip 3 at 200 | A new request must read the latest committed availability. |
| Original seats restored and terms removed | Zero result rows, while all six sailings still existed | An empty join can reflect **missing evidence about the query itself**. Check the rule and unit prerequisites independently before saying there are no departures. |

The separate owner removed the test tables, schema and temporary login. The experiment used PostgreSQL clients directly. It does not establish HTTP or model behavior.

## What these results change

A query can be syntactically valid, return plausible values and violate scope, time or completeness. Test at least two states for every important claim. Require both sensitivity to the right change and stability under an irrelevant change. These four examples belong in development, since anyone who reads them has already seen the answer key. Reserve different business structures for blind validation.
