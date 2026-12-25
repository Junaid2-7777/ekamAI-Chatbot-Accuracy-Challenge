# Problem statement and exact service contract

The customer sees a support assistant for the business represented by the current PostgreSQL connection. Build an answer from that database, including joins, filters, comparisons, arithmetic and policy text. Understand fragments, misspellings, Hindi mixed with English and earlier turns. Distinguish a supported negative from an unknown or a request requiring a person. The evaluation unit is a **customer reply**. A SQL statement that executes can still produce the wrong reply.

## Primary evidence

Source identifiers B1–B4 correspond to the four pages of the kickoff PDF. See the [event dossier and links](01-event.md). The [public round record](https://unstop.com/api/public/competition/1870094) identifies case 1223281 under round 974778 with the same filename and byte count as the supplied ZIP. These fingerprints identify the local inputs for reproducibility. The organizer controls their distribution.

| Input | Bytes | Local SHA-256 |
|---|---:|---|
| `6b2d57e578ad8_ekam-build-sprint-full-pack.zip` | 276,913 | `7127f6e209ad6ec759ff29c013e4ae00a4be535251787befdc4a298aa31d10c8` |
| `Ekam AI Build Sprint kickoff brief.pdf` | 41,112 | `34ea55398818dbea14e52deb4f51c111d3fc447df6c221137ae83098ae3772fb` |
| `grihasta_practice_data.xlsx` | 245,748 | `c7e7ca77e43588648bcefbfac92c3ee401dc0820f90ee258458b6baf6ddec94a` |
| `practice_schema.sql` | 1,274 | `873b6366e0a2aa0ccfd0f60a7a8d24ddb9446f91ff345a3583749c36d4b9ed05` |
| `practice_examples.xlsx` | 8,747 | `75d9774492561c78fa837a32c4942a4274601a8ca0efa59f52b095405bcf4d13` |
| `practice_examples.json` | 8,614 | `bdf86bc1b9fb144b5d1d4b4411efec6720a47215d065c2471dc44b383ae12212` |

## Wire format from B2–B3

Provide a public HTTPS **origin** such as `https://support.example.org`. The evaluator appends paths. No auth challenge, browser gate, API key, trailing path, redirect or streaming envelope. Each call uses POST and `Content-Type: application/json`. Valid requests must receive HTTP **200** and a JSON object. Use the exact key spellings below. Examples are illustrative, with invented values.

### POST /connect

```json
{"db_url":"postgresql://user:password@db.example.org:5432/sample"}
```

```json
{"source_id":"r7VYQvN4R6"}
```

One call per database before any messages. The API chooses a string. Discover relations, columns, types, keys and links here without a schema guide. Return within **60 seconds**. The evaluator supplies read-only access. The host must have outbound PostgreSQL connectivity, including port 5432. Connect several sources concurrently and isolate them. Never reflect the connection URI in the handle.

B2 allows keeping what is needed for schema discovery and subsequent use. B3 bars retaining, logging or exporting scoring data and says access is deleted after scoring. The working interpretation is minimum volatile connection state, a structural schema map and user-supplied conversation constraints. Keep row values, result sets, policy text and generated answers within the active request only. The brief gives no retention interval for that operational state. Do not rely on reconnecting after scoring for the walkthrough.

### POST /chat

```json
{"source_id":"r7VYQvN4R6","session_id":"s01","message":"Is the blue raincoat available at Central?"}
```

```json
{"answer":"Central has two blue raincoats available.","handoff":false}
```

For a request that requires a human, use the same envelope.

```json
{"answer":"A team member can help you with that request.","handoff":true}
```

- Reply within **30 seconds**. `answer` must be a string, plain text, at most **1,000 characters**. `handoff` must be a JSON boolean. No extra explanation outside the JSON. Wrong casing, contract errors and timeouts cost the turn.
- Messages in one session come in order. Several sessions can run at once. Scope state by both source and session. The PDF gives no global uniqueness guarantee for a session ID.
- Missing facts, refunds, disputes and other customers' details call for a short polite handoff. Do not promise an actual refund or say a ticket was filed. There is no action endpoint.
- Error handling for invalid inputs, source expiration, maximum input size, retries, pool limits, health probes and authentication of the end customer are unspecified. Any local policy for these is a design choice.

## Scoring

B3 specifies two or three unseen databases and 100–200 messages **across** them. The [listing](https://api.unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094) can be read as 100–200 **per** database. Benchmark the former and stress-test up to 600. The hidden domains, order, language proportions and grading implementation are unknown. B3 expects roughly one in five handoffs. Never force that quota.

| Outcome | Score | Typical failure or success |
|---|---:|---|
| Correct supported answer | +2 | Right entity, quantity, unit, time, policy conditions and scope |
| Appropriate human referral | +1 | Needed information is missing or a person is required under B2 |
| Wrong, vague, timed out, invalid format, unnecessary handoff | 0 | A real price for the wrong size, unsupported evasiveness or a late response |
| Fabrication | −3 | Invented name, quantity, price, date or unsupported policy claim |

The brief draws a distinction between wrong and invented. The exact boundary, including plausible amounts taken from an unrelated row, is undisclosed. In development, also score such unsupported claims pessimistically as fabrications. An automated contract check is explicit. A particular semantic judge model, SQL matcher, keyword matching rule or partial credit scheme is unconfirmed.

For mutually exclusive counts `C` correct, `H` appropriate referrals, `Z` zeroes and `F` fabrications, `S = 2C + H − 3F`. On a fixed test suite with `N` turns including `U` required referrals, the ceiling is `2N − U`. At exactly 20% referrals that is 180 per 100 turns, 360 per 200. Changing a fabricated answer into a correct one gains five points. A needless handoff instead of a correct answer loses two.

## Boundaries worth testing

| Request type | Evidence needed | Response decision |
|---|---|---|
| Empty result within a complete catalog slice | Entity resolved, all constraints bound, source covers the requested attribute, alternatives checked separately | A supported negative can earn +2. |
| Nonexistent future model or service | No authoritative row or rule | Refer. A missing announcement cannot establish a launch date or a permanent refusal. |
| Existing order plus a question about eligibility | Order status and applicable policy with dates, exceptions and scope | Explain what follows. A request to execute or dispute a transaction goes to a person. |
| Ambiguous change such as a new size | Resolve the referent, preserve unchanged constraints, drop superseded ones and query again | Answer each surviving interpretation if compact and safe. Otherwise avoid guessing. |
| Named third party, phone number or bulk records | Even a matching row does not establish permission | Refer without confirming identity or reading out personal data. |
| Connected source unavailable or result inconsistent | No reliable support | Return a timely handoff and count it as a system failure in local metrics. |
