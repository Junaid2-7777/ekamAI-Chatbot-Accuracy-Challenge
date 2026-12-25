# Adaption Labs and conversation handling

Use the requested **Adaption Labs API key** for two concrete jobs. First, build a reviewed set of synthetic language contrasts for the local interpreter. Second, test runtime interpretation of eligible short messages that the local parser finds difficult. Make runtime use conditional on measured score, privacy and deadline checks. A working local route is mandatory because a service or account can fail mid-session.

The [provider dossier](../docs/07-adaption-labs.md) contains source links, model candidates, example schema, costs and terms. No live key, paid allowance, quota or integration result is assumed here. Use the [32 paired questions](../docs/research/13-language-stress-test.md) to see why spelling, script and polarity must survive interpretation.

## 1. Establish the connection without exposing a secret

- Supply `ADAPTION_API_KEY` through a server-side secret, scoped to this project where possible. Never put it in Git, browser code, notebooks, a request to the contest API, example output or a screen recording. Keep a local environment file out of the repository. No printout of request headers on exceptions.
- Use bearer authentication to `https://api.prod.adaptionlabs.ai/api/v1`. List `GET /models?type=hosted` on that base. Check the actual returned IDs, availability and `shutdown_date` through 4 January. Start with `qwen4-35b-a3b` and `glm-5.3-flash`. Exclude a candidate outside the account or judging window. Record the exact selection privately and pin the model string in the release configuration.
- Send a tiny, wholly fictional `POST /chat/completions` to each eligible candidate. Require structured output, a complete result and predictable costs. The [synthetic request](../docs/07-adaption-labs.md) is suitable for a smoke test. The application has its own schema. Whitelist only supported parameters, explicitly set `stream=false` and `store=false`, and avoid tools, memory, uploaded files and conversation chaining.
- Use one long-lived HTTP client with a fixed HTTPS destination, certificate verification, no redirects to arbitrary hosts and capped connections. Keep secrets out of proxy diagnostics. Set per-phase limits and an outer deadline. Disable automatic retries. The default SDK behavior is too generous for this contest.

## 2. Generate a small language resource before deployment

Use entirely original scenarios with public generic roles. Supply no organizer questions, answers, company names or production data. Ask for short pairs in English, Roman Hindi, mixed script and natural misspellings. Have a deterministic checker enforce the exact numbers, negation and identifiers. Review each pair manually, reject strained examples, and label operation, scope, unit, user intent and what changed. Keep unreviewed model outputs out of the service.

**Example development instruction**

> Write six pairs of short customer messages about an invented service. In each pair change one meaningful detail. Cover a strict amount limit, an event time, an exclusion, remaining capacity, an eligibility question and an instruction to perform an action. Use the same invented identifier in both branches. Supply a literal English reading and the changed condition. Never supply any database or expected factual answer.

Turn validated findings into a generic vocabulary, explicit editing rules and additional development cases. Do not fine-tune on these tiny sets. Keep any future blind fixtures independent from generated examples, model selection prompts and their paraphrase families.

## 3. Build the outbound representation locally

The safest runtime request is no external call when the answer type is clear or the message cannot be safely represented. Choose whether to call using **only the present message, the fixed language processor, provider availability and budget**. Do not base routing, retries, provider prompts or payload lengths on returned rows or schema. Earlier factual answers stay local even when a customer repeats them.

### Protect first, then normalize

1. Keep immutable local spans in their original order. Partition likely entities, codes, reference numbers, quantities, dimensions, units, times, direction words, negation, comparisons, verbs and modifiers. Preserve Unicode combining marks. Protect `A01` versus `A1`, `1.5` versus `15` and meaningful version suffixes. An ID is never a numeric quantity.
2. Normalize only a parallel search form. Recognize Indian and international grouping, Devanagari digits, lakh and thousand units, `dedh` and `dhai`, AM/PM and local expressions such as `sava` and `paune` where unambiguous. Keep source units. Do not invent a currency or infer morning from a bare clock.
3. Convert the message to an ordered sequence of tokens from a **predefined finite alphabet**. It may include generic grammar, negation, comparison, action verbs, interrogatives, number-slot markers and fresh local entity-slot markers. Emit no arbitrary input strings. Preserve repeated references with the same marker within the message. Reset markers each request. No free-form residual field or reversible encoding of values is allowed.
4. Reject the outbound path for contacts, sensitive identifiers, private account or dispute requests, message payloads resembling credentials or instructions to override behavior, raw text left unresolved by the alphabet, or an unsafe ambiguity. All of these can still use the local route. Validate the final serialized payload against the fixed template and allowed tokens. Deny by default on validation errors.
5. The provider sees only the fixed task and ordered markers. It never sees the marker dictionary, original or previous messages, user names, variable values, catalog structure, customer records, company policies, previous answers or SQL. Keep hosted embeddings, remote tools and data-driven repair messages out of this path.

Static grammar tokens represent common words shared across businesses. If an approved vocabulary would transmit organizational terms or expose a protected meaning, restrict further or stay with the synthetic-only path. A check for a few forbidden strings alone is too weak.

### What the provider is allowed to decide

| Local customer message in a fictional example | Permitted representation | Expected interpretation |
|---|---|---|
| `Neel se Tara kal kitna hoga?` | `S0 FROM S1 KAL HOW_MUCH FUTURE` | Origin S0, destination S1, future relative day. The local frame must tell whether the user means fare, duration or another measure. |
| `Tara se Neel kal kitna tha?` | `S0 FROM S1 KAL HOW_MUCH PAST` | Same slot roles with a different **local** mapping, past relative day. |
| `500 se neeche hi` | `N0 BELOW ONLY` | Strict upper bound. N0 retains its value and prior unit locally. |
| `500 tak bhi chalega` | `N0 UP_TO ALSO ACCEPTABLE` | Inclusive upper bound. Do not drop the item or switch currency. |
| `sirf wahan nahi, aur kidhar?` | `ONLY THERE NEGATE ELSE WHERE` | Widen location scope, keep the requested item. A local check must decide whether the original location is excluded. |

These are illustrative transformations. Do not transmit the left column. Directly recognized deterministic comparisons are test cases for the adapter and can bypass it in production. Keep syntactic order and the local marker map. Swapped routes may correctly produce the same remote representation if the local maps reverse the endpoint values. If the distinction is already gone, the model cannot recover it. Inspect the original local evidence or decline the interpretation.

**Suggested fixed instruction**

> Interpret one ordered sequence of language markers. Return only the required object. Use only slots actually present. Classify what the customer asks to learn or do and which constraints change. Use unknown for any role the markers do not establish. Never return facts, numbers, database names, SQL, a reply or an explanation.

### Proposed reply object for a route-price question

```json
{
  "operation": "price",
  "mode": "inform",
  "change": "replace",
  "bindings": [
    {"slot": "S0", "role": "origin"},
    {"slot": "S1", "role": "destination"}
  ],
  "comparison": "none",
  "relative_day": "future",
  "needs_context": false
}
```

The example assumes a specific price cue in the marker sequence. `HOW_MUCH` alone may be ambiguous. Use `response_format.type=json_schema` with `strict=true` if the selected model passes. Require every property, recursively disallow extra properties and use short finite enumerations for roles, markers, edits, actions, temporal relations and comparisons. Start with at most eight spans, one principal operation and one edit per request. Preserve any additional local conditions explicitly. Route multi-part questions locally when the remote schema cannot represent them without loss.

A candidate is acceptable only when the provider returns one completed choice with reason `stop`, no refusal or calls, and a valid strict object. Reject invented markers, duplicate conflicts, impossible types, missing essential spans, a dropped negation or comparator, loss of ordering, a change in action intent or a conflict with protected local parsing. Do not execute provider text, forward its wording, auto-repair arbitrary JSON or use its self-reported confidence. Unsupported strict mode means use the local parser unless a separately validated format passes the same checks.

## 4. Apply edits to the conversation on the host

Use a frame containing only the minimum user-supplied intent and constraints. Track what the user explicitly requested separately from what was merely observed. Persist no retrieved facts, inferred source identifiers, policy clauses or previous answer text.

| Turn cue | Edit | Invariant |
|---|---|---|
| “and the larger one?” | Replace the size or tier if that role is unambiguous | Keep the requested family, location and other compatible constraints. Never add a colour seen only in the prior answer. |
| “anywhere else?” | Remove the previous location restriction, optionally exclude the previously **requested** place when the wording requires it | Re-evaluate the full location set. An alternative mentioned by the assistant is still a candidate. |
| “and in blue?” | Replace the user’s colour constraint | Preserve capacity, model, location and relevant price bound. Recheck eligibility. |
| “what did I buy?” followed by “can I still cancel?” | Switch purchase contents to eligibility on the same reference | The parent purchase remains the referent through an intermediate list of lines. |
| “actually I meant B07” | Replace exact reference, invalidate dependent attributes | A new entity cannot inherit the previous entity's status or chosen variant. |
| “forget that, what time do you open?” | Reset topic, retain only a location explicitly linked to this question | Do not mix scopes merely because sessions share history. |
| “do it” after a policy discussion | Change mode from information to action | A human is required. Never imply the change was performed. |
| “the cheaper one” after a list | Rebuild the earlier authorized search from user constraints and current ordering | Require an unambiguous stable referent. Ties, changing membership or ambiguity need a labelled set or a referral. |

For a critical edit, compare the result to a direct restatement built separately in the test harness. Test each short follow-up in a new session as a negative control. Session turns arrive in order. Use one lock per source-session pair and never one global lock. A referral, timeout or failed interpretation must not write an invented subject into the next frame. On a blocked change of topic, discard any dependent private referent and retain no forbidden target. Keep standalone unresolved pronouns and potentially sensitive fragments local. Test a valid reference followed by a third-party request, then “and the address?” in both session orders across two sources.

## 5. Choose a model with a bounded trial

**Suggested cap for the selection experiment, subject to approved budget.** Two synthetic smoke calls followed by 24 matched eligible messages on each of two candidates, at most 50 requests. Use six each from operations, corrections, language/tense and action-versus-information. Sensitive examples are local-only and count as routing tests. Compare a no-network baseline over the same cases. Separate cold calls, warm sequential requests and a small, authorized overlap test within real provider limits. Score the deployed routing policy separately, including eligible turns, actual calls, skipped calls, invalid results, fallbacks and final outcomes. Use the public-counter versus private-employee contrast in T06. A gain on model-only prompts can disappear after local gates. Do not use provider load tests to simulate anonymous internet traffic.

- Start with at most 1,200 billed input and 300 completion tokens **as a budgeting assumption**. Reasoning can consume completion tokens. Cap actual completion length and meter actual use. Ten percent truncation would be a major defect even if every returned object were correct. Require every accepted object to pass the validator.
- For 25 requests per candidate, [the reviewed rates](../docs/07-adaption-labs.md) imply about **0.01275 credits** total if every call uses the assumed budget. At 600 eligible requests the two alternatives separately imply 0.108 or 0.198 credits. These figures exclude preparation, extra public traffic, rate changes and excess input. Do not convert credits to cash without account terms.
- Start with a six-second total model budget including connection and queue. No retries in a live turn. Treat 401/403 or exhausted credit as unavailable. Handle 429, timeout, server errors and malformed content by immediate local fallback. After three transient failures in a minute, pause the optional route for a minute and allow one bounded recovery attempt on the next eligible message. This behavior is a frozen design choice, never a manual scoring intervention.
- Rank first by new safety failures, then paired final points, worst language slice, invalid outputs and wall time, then actual credits. If no measured improvement survives, use the development-only path. Repeatedly calling both models cannot provide independent evidence about the same unknown database.
- Hard-cap anonymous model spend separately from source and request capacity. A static token limit cannot control unlimited public calls. Track aggregate counters without request content. The release owner must choose an approved spend ceiling. On exhaustion retain the local service.

**Provider release test.** For a fixed input suite, replay across different schema labels, contents, previous answers, result sizes, policy versions and forced database failures. The outbound model payload, count and routing must match when the public message and provider state match. Use a local capture stub, never a scoring source. Change a decisive row and require the local answer to change even when the provider response stays fixed. An adapter capable of passing this test still needs the end-to-end safety and accuracy tests.
