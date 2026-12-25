# Dependency inventory

The [project metadata](../pyproject.toml) specifies CPython 3.13 and the entry points in the [setup guide](getting-started.md). [uv.lock](../uv.lock) records the exact PyPI artifacts, platform markers and hashes. Packages are installed from that lock. The repository includes no vendor tree, model weights or third-party competition solution.

Use the original distribution's metadata and notice files for attribution and terms. The following table reports the license labels in the installed distributions on the reference Windows host. Origin links identify the particular upstream releases. An upstream component retains its own terms. This inventory does not grant rights over those components or change the project's [license](../LICENSE).

## Direct uses

| Area | Direct packages and role |
|---|---|
| Service | FastAPI validates the two POSTs using Pydantic. Uvicorn runs the standalone service. |
| SQL | Psycopg with its binary distribution supplies asynchronous PostgreSQL connections and safe identifiers. Certifi provides the TLS trust roots. |
| Evidence | Regex handles text patterns, RapidFuzz scores names, python-dateutil parses dates and tzdata supplies time zone data where needed. |
| Hosted continuity | Cryptography supplies authenticated encryption. Vercel Cache provides a regional, evictable store for encrypted conversation constraints. |
| Experiment client | HTTPX drives the isolated test client and the optional Adaption experiment. The latter's Python module is excluded from the hosted artifact. |
| Development | Pytest, pytest-asyncio and coverage run checks. Ruff formats and lints. Openpyxl reads the organizer workbooks. Python-dotenv reads the private key only for the explicit live trial. |

## Resolved distributions

Runtime includes transitive dependencies and packages available to the server environment. An installed telemetry API by itself does not configure an exporter. The application has no tracing exporter. The Emscripten-only dependency in the universal lock is inapplicable on the reference and deployment platforms.

### Runtime and supporting libraries

| Source | Version | Reported terms |
|---|---|---|
| [annotated-doc](https://pypi.org/project/annotated-doc/0.0.7/) | 0.0.7 | MIT |
| [annotated-types](https://pypi.org/project/annotated-types/0.8.0/) | 0.8.0 | MIT |
| [anyio](https://pypi.org/project/anyio/4.16.0/) | 4.16.0 | MIT |
| [certifi](https://pypi.org/project/certifi/2026.11.20/) | 2026.11.20 | MPL-2.0 |
| [cffi](https://pypi.org/project/cffi/2.1.1/) | 2.1.1 | MIT-0 |
| [click](https://pypi.org/project/click/8.5.1/) | 8.5.1 | BSD-3-Clause |
| [cryptography](https://pypi.org/project/cryptography/51.0.1/) | 51.0.1 | Apache-2.0 OR BSD-3-Clause |
| [fastapi](https://pypi.org/project/fastapi/0.168.5/) | 0.168.5 | MIT |
| [h11](https://pypi.org/project/h11/0.16.0/) | 0.16.0 | MIT |
| [httpcore](https://pypi.org/project/httpcore/1.0.9/) | 1.0.9 | BSD-3-Clause |
| [httpcore2](https://pypi.org/project/httpcore2/2.18.2/) | 2.18.2 | BSD-3-Clause |
| [httpx](https://pypi.org/project/httpx/0.29.0/) | 0.29.0 | BSD-3-Clause |
| [httpx2](https://pypi.org/project/httpx2/2.18.2/) | 2.18.2 | BSD-3-Clause |
| [idna](https://pypi.org/project/idna/3.22/) | 3.22 | BSD-3-Clause |
| [opentelemetry-api](https://pypi.org/project/opentelemetry-api/1.46.2/) | 1.46.2 | Apache-2.0 |
| [psycopg](https://pypi.org/project/psycopg/3.3.11/) | 3.3.11 | LGPL-3.0-only |
| [psycopg-binary](https://pypi.org/project/psycopg-binary/3.3.11/) | 3.3.11 | LGPL-3.0-only |
| [pycparser](https://pypi.org/project/pycparser/3.12/) | 3.12 | BSD-3-Clause |
| [pydantic](https://pypi.org/project/pydantic/2.14.4/) | 2.14.4 | MIT |
| [pydantic-core](https://pypi.org/project/pydantic-core/2.50.5/) | 2.50.5 | MIT |
| [python-dateutil](https://pypi.org/project/python-dateutil/2.9.0.post0/) | 2.9.0.post0 | Apache-2.0 and BSD terms, see LICENSE |
| [rapidfuzz](https://pypi.org/project/rapidfuzz/3.14.7/) | 3.14.7 | MIT |
| [regex](https://pypi.org/project/regex/2026.12.23/) | 2026.12.23 | Apache-2.0 AND CNRI-Python |
| [six](https://pypi.org/project/six/1.17.0/) | 1.17.0 | MIT |
| [starlette](https://pypi.org/project/starlette/1.11.2/) | 1.11.2 | BSD-3-Clause |
| [truststore](https://pypi.org/project/truststore/0.10.5/) | 0.10.5 | MIT |
| [typing-extensions](https://pypi.org/project/typing-extensions/4.16.0/) | 4.16.0 | PSF-2.0 |
| [typing-inspection](https://pypi.org/project/typing-inspection/0.4.5/) | 0.4.5 | MIT |
| [tzdata](https://pypi.org/project/tzdata/2026.6/) | 2026.6 | Apache-2.0 |
| [uvicorn](https://pypi.org/project/uvicorn/0.58.0/) | 0.58.0 | BSD-3-Clause |
| [vercel-cache](https://pypi.org/project/vercel-cache/0.9.1/) | 0.9.1 | MIT |
| [vercel-headers](https://pypi.org/project/vercel-headers/0.8.0/) | 0.8.0 | MIT |
| [vercel-internal-telemetry](https://pypi.org/project/vercel-internal-telemetry/0.9.2/) | 0.9.2 | MIT |
| [vercel-oidc](https://pypi.org/project/vercel-oidc/0.13.1/) | 0.13.1 | MIT |

### Development only

| Source | Version | Reported terms |
|---|---|---|
| [colorama](https://pypi.org/project/colorama/0.4.6/) | 0.4.6 | BSD (see LICENSE.txt) |
| [coverage](https://pypi.org/project/coverage/7.18.0/) | 7.18.0 | Apache-2.0 |
| [et-xmlfile](https://pypi.org/project/et-xmlfile/2.0.0/) | 2.0.0 | MIT |
| [iniconfig](https://pypi.org/project/iniconfig/2.3.1/) | 2.3.1 | MIT |
| [openpyxl](https://pypi.org/project/openpyxl/3.1.5/) | 3.1.5 | MIT |
| [packaging](https://pypi.org/project/packaging/26.4/) | 26.4 | Apache-2.0 OR BSD-2-Clause |
| [pluggy](https://pypi.org/project/pluggy/1.7.0/) | 1.7.0 | MIT |
| [pygments](https://pypi.org/project/pygments/2.21.1/) | 2.21.1 | BSD-2-Clause |
| [pytest](https://pypi.org/project/pytest/9.2.0/) | 9.2.0 | MIT |
| [pytest-asyncio](https://pypi.org/project/pytest-asyncio/1.5.0/) | 1.5.0 | Apache-2.0 |
| [python-dotenv](https://pypi.org/project/python-dotenv/1.2.4/) | 1.2.4 | BSD-3-Clause |
| [ruff](https://pypi.org/project/ruff/0.17.8/) | 0.17.8 | MIT |

The test harness invokes a separately installed PostgreSQL server. It never packages the server or the organizer ZIP. No Adaption-hosted weights are copied to the server. Model identifiers and the experiment decision are recorded in the [build log](../plan/10-build-log.md).
