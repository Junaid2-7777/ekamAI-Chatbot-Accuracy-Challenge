"""Optional, bounded classification of current-message grammar. No database dependencies."""

import asyncio
import json
import re
from collections import Counter, deque
from dataclasses import dataclass
from time import monotonic
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict

from support.language import blocked, tokens

URL = "https://api.prod.adaptionlabs.ai/api/v1/chat/completions"
MODELS = ("gemma-4-31b-it", "gemma-4-26b-a4b-it")
_MARKERS = {
    "ASK": "what which how kya can could am is are does do did when will would may hai hain कितने क्या",
    "CHANGE": "instead actually change replace rather correction बल्कि matlab",
    "ADD": "and plus also aur bhi",
    "OTHER": "else other anywhere another",
    "WITH": "including includes include with",
    "EXCLUDE": "without exclude excluding except",
    "NEGATE": "not no never nahi मत नहीं",
    "PAST": "was were yesterday earlier last tha thi theen hua बीता थी था",
    "FUTURE": "tomorrow next upcoming future hoga hogi agle होगी होगा",
    "KAL": "kal",
    "NOW": "now today currently",
    "LEFT": "left remaining remain spare vacant empty unfilled khali baaki बची खाली",
    "CAPACITY": "capacity maximum limit fit max holds accommodates",
    "AVAILABLE": "available availability stock openings free",
    "COUNT": "many number count kitna कितनी",
    "PRICE": "price fee fees rate rates cost costs charges rent fare tariff rs inr rupaye value कितने कीमत",
    "PAY": "pay paying payable dena spend run worth",
    "EACH": "each per apiece",
    "MIN": "cheapest least minimum lowest affordable",
    "MAX": "costliest highest most",
    "LIST": "list show options suggest find",
    "HOURS": "hour hours opening opens open closing closes timing timings",
    "UNDER": "below under",
    "UP_TO": "upto within tak",
    "ABOVE": "above over",
    "FROM": "from se",
    "TO": "to towards",
    "AT": "at in mein near पर",
    "ONLY": "only just",
    "TOTAL": "total altogether",
    "UNITS": "slot slots seat spots spot passes places tickets units seats pieces people",
    "ACTION": "renew book reserve issue apply register change enroll sign",
    "ELIGIBILITY": "eligible qualify allowed possible permitted",
    "REQUEST": "please pls plz",
    "SELF": "i me my mujhe mera main",
    "YOU": "you your",
    "SAME": "same this that it one these there those",
    "FOR": "for on of about ka ki ke ko liye",
    "MUCH": "much",
    "ARTICLE": "the a an aap hoon ho",
}
_WORD = {k: marker for marker, words in _MARKERS.items() for k in words.split()}
_SLOT = re.compile("[SN][0-7]")
_SENSITIVE = re.compile(
    r"(?i)(?:[<>@:/\\#=]|[0-9]{5}|[\d_]{3,}[-_]\d|\b(?:helpdesk|address|people named|login|access|"
    r"reference|ref|transaction|order|shipment|tracking|account|ticket|invoice|payment|booking|"
    r"member|customer|bank|manager|doctor|names?|dob|contacts?|telephone|phones?|emails?|call|sms|pin|code|"
    r"id|credit|whatsapp|message|employee|friend|prompt|ignore|instructions?|refund|charged)\b)"
)


@dataclass(frozen=True, slots=True)
class Markers:
    sequence: tuple[str, ...]

    @property
    def slots(self):
        return [x for x in self.sequence if _SLOT.fullmatch(x)]


def project(message: str) -> Markers | None:
    """Replace *every* literal. Unknown text and numbers cannot enter the outbound alphabet."""
    if len(message) > 280 or blocked(message) or _SENSITIVE.search(message):
        return None
    parts = tokens(message, language=True)
    if not 2 <= len(parts) <= 34:
        return None
    sequence = []
    n = 0
    for word in parts:
        if label := _WORD.get(word):
            sequence.append(label)
        else:
            if n == 8:
                return None
            kind = "N" if re.fullmatch(r"\d+(?:[.,]\d+)?", word) else "S"
            sequence.append(f"{kind}{n}")
            n += 1
    if not set(sequence) & {
        "PRICE",
        "LIST",
        "LEFT",
        "AVAILABLE",
        "CAPACITY",
        "COUNT",
        "HOURS",
        "PAY",
        "MIN",
        "MAX",
        "UNITS",
        "ELIGIBILITY",
        "ACTION",
    }:
        return None
    return Markers(tuple(sequence))


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)
    operation: Literal[
        "price",
        "stock",
        "capacity",
        "hours",
        "minimum",
        "maximum",
        "list",
        "count",
        "total",
        "eligibility",
        "unknown",
    ]
    mode: Literal["inform", "action", "unknown"]
    change: Literal["replace", "add", "exclude", "none"]
    comparison: Literal["lt", "le", "gt", "none"]
    time: Literal["past", "future", "none"]
    negative: bool
    slots: list[str]


_SCHEMA = Decision.model_json_schema()
_SCHEMA["properties"]["slots"]["items"]["enum"] = [kind + str(i) for kind in "SN" for i in range(8)]
_INSTRUCTIONS = """Classify only these ordered grammar markers. Output a single object conforming to the schema.
Copy all S and N placeholders exactly once in order to slots, omitting every other marker. N is numeric.
Use inform for questions and action for requests to perform a change. A list request is inform.
LEFT with UNITS means stock, CAPACITY means maximum possible size, and PRICE or PAY means price.
Use minimum and maximum for cheapest and most expensive. Under is lt, UP_TO is le and above is gt.
Use past or future only for explicit PAST or FUTURE. Use negative only for NEGATE.
Use replace for CHANGE, exclude for EXCLUDE, add for ADD. Otherwise choose none. Use unknown if ambiguous. Never answer the request."""


def _unique(items):
    d = dict(items)
    if len(d) != len(items):
        raise ValueError()
    return d


def _check(markers: Markers, d: Decision):
    words = set(markers.sequence)
    if d.slots != markers.slots or d.negative != ("NEGATE" in words):
        return False
    for selected, options in (
        (d.comparison, {"UNDER": "lt", "UP_TO": "le", "ABOVE": "gt"}),
        (d.change, {"CHANGE": "replace", "EXCLUDE": "exclude", "ADD": "add"}),
        (d.time, {"PAST": "past", "FUTURE": "future"}),
    ):
        expected = {options[w] for w in words & options.keys()} or {"none"}
        if expected != {selected}:
            return False
    if d.mode != "inform" or ("ACTION" in words and not words & {"ASK", "ELIGIBILITY"}):
        return False
    indicators = {
        "price": {"PRICE", "PAY", "MUCH", "EACH"},
        "stock": {"LEFT", "AVAILABLE", "UNITS"},
        "capacity": {"CAPACITY", "TOTAL"},
        "count": {"COUNT", "UNITS"},
        "minimum": {"MIN"},
        "maximum": {"MAX"},
        "hours": {"HOURS"},
        "list": {"LIST", "AVAILABLE"},
        "total": {"TOTAL", "PAY"},
        "eligibility": {"ELIGIBILITY"},
    }
    return bool(words & indicators.get(d.operation, set()))


def proposal(original: str, suggestion: Decision | None) -> str:
    """A hint cannot override a local decision, a literal comparison, polarity or tense."""
    if original or suggestion is None or suggestion.mode != "inform" or suggestion.negative:
        return original
    if suggestion.time != "none" or suggestion.change != "none" or suggestion.comparison != "none":
        return original
    return (
        suggestion.operation
        if suggestion.operation in {"stock", "price", "hours", "capacity"}
        else original
    )


class Interpreter:
    def __init__(
        self, key: str, model: str = MODELS[0], *, limit: int = 24, timeout: float = 6.0, transport=None
    ):
        if model not in MODELS or not 0 <= limit <= 1000 or not 0 < timeout <= 6:
            raise ValueError("Unsupported configuration")
        self.model = model
        self.remaining = limit if key.strip() else 0
        self.counts = Counter()
        self.failures = deque()
        self.resume = 0
        self.lock = asyncio.Semaphore(2)
        self.timeout = timeout
        self.client = httpx.AsyncClient(
            verify=True,
            trust_env=False,
            follow_redirects=False,
            headers={"Authorization": "Bearer " + key.strip()},
            transport=transport,
            timeout=httpx.Timeout(5, connect=2, write=1, pool=0.3),
            limits=httpx.Limits(max_connections=2, max_keepalive_connections=2),
        )

    async def close(self):
        await self.client.aclose()

    async def _call(self, m):
        now = monotonic()
        if self.remaining <= 0 or now < self.resume:
            self.counts["skipped"] += 1
            return None
        if self.resume:
            # Exactly one half-open probe. Success closes the circuit.
            self.resume = now + 60
        self.remaining -= 1
        self.counts["attempts"] += 1
        payload = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": _INSTRUCTIONS},
                {"role": "user", "content": " ".join(m.sequence)},
            ],
            "reasoning_effort": "none",
            "temperature": 0,
            "stream": False,
            "store": False,
            "max_completion_tokens": 300,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "markers", "strict": True, "schema": _SCHEMA},
            },
        }
        async with self.client.stream("POST", URL, json=payload) as r:
            if r.status_code in {401, 402, 403}:
                self.remaining = 0
            if r.status_code != 200:
                self.counts["http_" + str(r.status_code)] += 1
                raise ValueError()
            raw = bytearray()
            async for block in r.aiter_bytes():
                if len(raw) + len(block) > 32768:
                    raise ValueError()
                raw.extend(block)
        data = json.loads(raw, object_pairs_hook=_unique)
        for field in ("prompt_tokens", "completion_tokens"):
            n = data.get("usage", {}).get(field, 0)
            if type(n) is int and 0 <= n <= 100000:
                self.counts[field] += n
        (choice,) = data["choices"]
        message = choice["message"]
        if choice["finish_reason"] != "stop" or any(
            message.get(k) for k in ("refusal", "tool_calls", "function_call")
        ):
            raise ValueError()
        result = Decision.model_validate(json.loads(message["content"], object_pairs_hook=_unique))
        self.resume = 0
        if not _check(m, result):
            self.counts["rejected"] += 1
            return None
        self.counts["accepted"] += 1
        return result

    async def interpret(self, message: str) -> Decision | None:
        if not (m := project(message)):
            self.counts["ineligible"] += 1
            return None
        try:
            async with asyncio.timeout(self.timeout), self.lock:
                return await self._call(m)
        except Exception as e:
            self.counts[
                "timeout" if isinstance(e, (TimeoutError, httpx.TimeoutException)) else "invalid"
            ] += 1
            now = monotonic()
            self.failures.append(now)
            while self.failures and self.failures[0] < now - 60:
                self.failures.popleft()
            if len(self.failures) >= 3 or self.resume:
                self.resume = now + 60
                self.failures.clear()
            return None
