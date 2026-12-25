# Adaption Labs for this sprint

**Provider decision.** Use the requested Adaption Labs API for language understanding. Keep relation discovery, query construction, row access, policy resolution, calculations, verification and final customer text inside the service. This is a proposed integration based on public documentation reviewed on 25 December 2026. No key was obtained, printed or tested, and no inference call or purchase was made. Availability to a particular account, pricing at execution, effective rate limits, token throughput and answer quality remain unmeasured.

## Why the data boundary matters

B3 of the [challenge brief](02-contract.md) permits hosted models and also prohibits exporting, storing or logging scoring database data. The [Adaption privacy notice](https://adaptionlabs.ai/privacy-policy) dated 24 February 2026, sections 6 and 9, describes processing of input, output and personal information by third-party AI service providers and general retention practices. Its section 15 assurance about self-hosted processing is specifically about Google user data. The [terms](https://adaptionlabs.ai/terms-of-service), same date, section 23 mentions performance-related and usage data. Read the rendered policy embeds. The site's alternate Markdown summaries omit these details.

A request with `store=false` disables a retrieval feature. It does not establish zero processing, a particular contractual retention period for all telemetry or permission to send database material. A zero-retention account would still involve transmission. Do not send relation names, sampled values, schema descriptions, policies, credentials, SQL, results, previous answers, identifiers, personal details or error bodies to the provider. Do not use remote embeddings over database content. Do not send such data to a separate evaluation or tracing service either.

**Most conservative option.** Use Adaption on original synthetic paraphrases, role vocabulary and parser tests during development, freeze the reviewed resources, then run locally. For a runtime Adaption call, construct a closed-vocabulary representation of the current user's language before any database access. Keep variable spans, record IDs, names, sensitive requests and values local. If a message cannot be converted safely, process it locally. A real customer deployment would require separate privacy and identity decisions.

## Integration surface

| Concern | Verified interface | Consequence |
|---|---|---|
| Credentials | [Create API keys](https://docs.adaptionlabs.ai/introduction/create-api-keys) and [authentication examples](https://docs.adaptionlabs.ai/tools/other-coding-agents/) use `ADAPTION_API_KEY` and bearer authentication. Keys are organization-bound. | Use a server-side secret store. Keep the key out of the incoming unauthenticated challenge endpoints, browser, source URL, demo and logs. No unnecessary MCP, dataset or stack connection. |
| Check entitlement | [List models](https://docs.adaptionlabs.ai/api/resources/models/methods/list/) describes `GET https://api.prod.adaptionlabs.ai/api/v1/models?type=hosted`. A model may have a `shutdown_date`. | Verify the two pinned candidate IDs under the real key before selection. Exclude a shutdown in the judging window. Catalog visibility alone does not test chat features. |
| Recommended endpoint | [Chat Completions reference](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create/) documents `POST https://api.prod.adaptionlabs.ai/api/v1/chat/completions`. The `/api/v1` prefix belongs in the base URL for a compatible client. | Use one non-streaming direct hosted model. The public evaluator's `/chat` is an entirely separate endpoint. |
| Output | `response_format.type` supports `json_schema` with named schema and `strict`, or `json_object`. `max_completion_tokens` includes reasoning. Effort levels differ by model. | Use a compact schema. Test each model. Validate locally even when strict mode is accepted. Do not send both token-limit parameters. |
| Completion | The response exposes `choices[].finish_reason`, message content, refusal, possible tool calls, and usage. | Accept only one complete, non-refused, schema-valid response with an allowed reason of `stop`. Discard truncated output and unexpected calls. Never echo model text or internal reasoning. |
| State | [Responses guide](https://docs.adaptionlabs.ai/inference-stacks/generate-a-model-response) documents opt-in 30-day retrieval for stored Responses. [Chat reference](https://docs.adaptionlabs.ai/api/resources/chat/subresources/completions/methods/create/) has a separate `store` switch. | Explicitly set false. Avoid response chaining, stacks with memory, connectors and history uploads. Do not transfer Responses defaults to Chat Completions. |
| Retries | [Adaption Python SDK](https://docs.adaptionlabs.ai/api/python/) describes two retries and a one-minute default request timeout. | Both defaults can exceed the 30-second turn budget. Disable SDK retries and set an overall monotonic deadline. Different clients need their own explicit configuration. |
| Limits | Reviewed API pages describe error handling but did not establish a universal requests/minute, tokens/minute or concurrent-call allowance for this account. | Run a bounded, synthetic preflight before relying on any model. Observe actual quota signals, honor retry delays only within budget and stop on auth or exhausted credit. |

## Model and cost snapshot

[Adaption hosted model table](https://docs.adaptionlabs.ai/inference-stacks/models) lists credits per million tokens and combined context limits. The displayed rates are rounded. The worked estimates use **uncached** input at 1,200 tokens and 300 billed output tokens per request. No cash conversion, free allocation, cache discount or budget authorization is assumed.

| Hosted ID | Context tokens | Input / cached input / output | 200 calls | 600 calls |
|---|---:|---:|---:|---:|
| `qwen4-35b-a3b` | 1,048,576 | 0.06 / 0.003 / 0.36 | 0.036 | 0.108 |
| `glm-5.3-flash` | 1,048,576 | 0.15 / 0.03 / 0.50 | 0.066 | 0.198 |
| `deepseek-v4.1-flash-1017` | 1,048,576 | 0.30 / 0.006 / 1.20 | 0.144 | 0.432 |
| `gemma-4-26b-a4b-it` | 256,000 | 0.077 / 0.043 / 0.26 | 0.03408 | 0.10224 |
| `gemma-4-31b-it` | 256,000 | 0.09 / 0.05 / 0.34 | 0.042 | 0.126 |
| `nemotron-SEA-LION-v4.8-120b-a12b` | 262,144 | 0.08 / 0.016 / 0.45 | 0.0462 | 0.1386 |
| `qwen3.5-397b` | 131,072 | 0.55 / 0.23 / 3.50 | 0.342 | 1.026 |
| `qwen-SEA-LION-v5-397b-a17b-plus` | 262,144 | 0.55 / 0.23 / 3.50 | 0.342 | 1.026 |
| `glm-5.2` | 786,432 | 1.40 / 0.26 / 4.40 | 0.600 | 1.800 |

Compute `calls × (input_tokens × input_rate + output_tokens × output_rate) / 1,000,000`. For 600 first attempts plus 120 additional calls on the same model, the two leading trial candidates above would cost approximately 0.1296 and 0.2376 credits respectively under those assumptions. These are planning examples. Public traffic, testing, reasoning overhead and retries all change the actual bill. Meter and cap them independently. A long context limit is irrelevant to permission to transfer data.

## A synthetic compatibility probe

This is a proposed test payload, not the application prompt. Its input contains a fixed vocabulary and local markers. No database or conversation payload is needed. The intended result is a quantity lookup with a location slot. Every missing, extra or invalid field should have an explicit failure path.

```json
{
  "model": "qwen4-35b-a3b",
  "messages": [
    {"role": "system", "content": "Classify the request. Use the supplied slots without inventing values."},
    {"role": "user", "content": "SLOT_A kitne bache hain SLOT_B mein?"}
  ],
  "store": false,
  "stream": false,
  "max_completion_tokens": 300,
  "response_format": {
    "type": "json_schema",
    "json_schema": {
      "name": "request_kind",
      "strict": true,
      "schema": {
        "type": "object",
        "properties": {
          "operation": {"type": "string", "enum": ["quantity", "price", "unknown"]},
          "location": {"type": "string", "enum": ["SLOT_A", "SLOT_B", "none"]}
        },
        "required": ["operation", "location"],
        "additionalProperties": false
      }
    }
  }
}
```

Start by comparing `qwen4-35b-a3b` and `glm-5.3-flash` on the **same** de-identified synthetic prompts, with a stronger candidate only if measured errors justify it. The first two are low-cost trial choices. No throughput or Hinglish advantage is inferred from names. Verify JSON Schema support, output-token exhaustion, refusal handling and latency on a cold and warm connection.

Rank candidates by downstream points, false assertions, missed required slots, per-language differences, p95 latency, rejected outputs and total credits. Test when the provider is down. If a candidate fails structured output, the fallback must still meet the local validator or be discarded. A correctly formatted plan can still choose the wrong predicate. Only local evidence can authorize an answer.
