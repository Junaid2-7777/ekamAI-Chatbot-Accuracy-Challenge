# Ekam support API

A customer can ask which items are available, narrow the list by price and then ask “What about the other store?” The API resolves each turn against a connected PostgreSQL database.

**[Live API origin](https://ekam-support.vercel.app)** · [Request contract](docs/02-contract.md) · [Setup and verification](docs/09-running.md)

Send JSON to `POST /connect`, then `POST /chat`. Opening the root in a browser returns 404 by design.

## How it works

The service inspects keys and columns, binds customer language to public labels, follows typed relationships and checks arithmetic, dates, units and policy conditions. A follow-up reuses customer constraints and reads fresh facts. It can distinguish a historical charge from today’s price and store stock from a catalog total.

Ambiguous evidence, private data and requests to act go to a person. The deployed service uses local interpretation. Adaption Labs experiments use synthetic examples only.

## Reproduce

Authorized operators need Python 3.13, uv and PostgreSQL server tools. These commands create disposable local databases.

```sh
uv sync --frozen
uv run python -m evaluation.run development
uv run python -m evaluation.run language
uv run pytest -q
```

For practice, obtain the ZIP from the [Build Weekend round](https://unstop.com/hackathons/ekam-ai-build-sprint-chatbot-accuracy-challenge-ekamapps-1870094/case-submissions/974778) and place it unopened in the root. Private tests skip without it. Optional provider experiments read `ADAPTION_API_KEY` from an ignored local `.env`. Local scores measure these fixtures. New schema conventions, missing relationships and cache eviction can cause referrals.

[Build decisions](plan/10-build-log.md) · [Research](docs/README.md) · [License](LICENSE)
