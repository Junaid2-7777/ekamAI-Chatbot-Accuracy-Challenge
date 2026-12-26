# Ekam · PostgreSQL support API

**[Watch the 2:54 demo](https://drive.google.com/file/d/1mDheq2gsJT47CtZTU4yRMtBEKbHJq0S8/view?usp=drivesdk)** · [API contract](docs/02-contract.md) · [Benchmarks](docs/10-benchmarks.md) · [JSON](docs/benchmarks.json)

Ekam answers English, Hindi and Hinglish questions with read-only queries.

> **Customer** — How many seats left in Clay Basics?\
> **Ekam** — Clay Basics has 4 seats available.
>
> **Customer** — Could 5 people fit?\
> **Ekam** — No, Clay Basics has 4 seats available.

![Four confirmed, two held, four available.](docs/seats.svg)

Ekam remembers the class and rechecks [enrolments](evaluation/development.py). Expired holds don’t count.

**Base URL** · `https://ekam-support.vercel.app`

`POST /connect` maps unfamiliar schemas. `POST /chat` checks prices, stock and policies. Insufficient evidence, private details and booking requests trigger `handoff: true`.

## Benchmark highlights

Known fixtures | Turns | Points | Sessions
:---|---:|---:|---:
[Practice](docs/03-practice-database.md) | 30/30 | 55/55 | 26/26
[Language](evaluation/language.py) | 61/61 | 114/114 | 61/61
[Four businesses](evaluation/development.py) | 60/60 | 108/108 | 52/52
**Total** | **151/151** | **277/277** | **139/139**

- **Regression** · 596/596 tests passed.
- **Decisions** · 126/126 factual answers, 25/25 required handoffs, 29/29 contrast pairs.
- **Local load** · 1,100/1,100 checks. 53.2 ms p95 across three databases, 12 workers.
- **Hosted** · 378/378 chats, 12/12 route checks.
- **[Extended tests](docs/10-benchmarks.md#extended-tests)** · 42/42 interpreter points, 192/192 handoffs across 48 schemas, 762/762 paraphrased handoffs, 6,000 HTTP turns without transport errors.

[Unseen schemas and replays](docs/10-benchmarks.md#unseen-schemas)

## Run locally

[Python 3.13, uv, PostgreSQL and practice ZIP](docs/09-running.md)

```sh
uv sync --frozen
uv run python -m evaluation.run development --show all
uv run pytest -q
```

Production makes zero model calls. Synthetic Adaption Labs tests use `ADAPTION_API_KEY` in `.env`.
