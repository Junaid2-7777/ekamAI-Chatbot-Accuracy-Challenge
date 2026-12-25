"""Independent HTTP schedule and fact assertions for owned fixtures. No production imports."""

import math
import random
import re
import statistics
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

import httpx

from evaluation.http import chat


def normalized(answer: str):
    answer = re.sub(r"(?<=\d),(?=\d)", "", answer.casefold())
    return re.sub(r"\s+", " ", answer).strip()


@dataclass(frozen=True)
class Turn:
    key: str
    session: str
    message: str = field(repr=False)
    must: tuple[str, ...] = ()
    forbidden: tuple[str, ...] = ()
    handoff: bool | None = False
    group: str = ""

    def grade(self, body):
        s = normalized(body["answer"])
        if any(re.search(p, s) for p in self.forbidden):
            return "F"
        if body["handoff"]:
            if not re.search(r"team member|someone|human|agent|representative", s) or len(s) > 200:
                return "Z"
            return "H" if self.handoff else "Z"
        if self.handoff:
            return "F"
        return "C" if all(re.search(p, s) for p in self.must) else "Z"


@dataclass(frozen=True)
class Result:
    turn: Turn
    code: str
    ms: float
    body: dict = field(repr=False)
    fault: str | None = None


def schedule(client, source, cases, *, seed=79, workers=4, prefix=""):
    sessions = defaultdict(list)
    for turn in cases:
        sessions[turn.session].append(turn)
    groups = list(sessions.values())
    random.Random(seed).shuffle(groups)

    def play(group):
        results = []
        for turn in group:
            start = time.perf_counter()
            try:
                body = chat(client, source, prefix + turn.session, turn.message)
            except (httpx.HTTPError, ValueError, TypeError, KeyError) as exc:
                results.append(
                    Result(turn, "Z", (time.perf_counter() - start) * 1000, {}, type(exc).__name__)
                )
            else:
                ms = (time.perf_counter() - start) * 1000
                results.append(Result(turn, turn.grade(body), ms, body))
        return results

    with ThreadPoolExecutor(max_workers=workers) as pool:
        by_key = {r.turn.key: r for group in pool.map(play, groups) for r in group}
    if len(by_key) != len(cases):
        raise ValueError("Every scheduled turn needs a unique evaluation ID.")
    return [by_key[turn.key] for turn in cases]


def summary(results):
    scored = [r for r in results if r.turn.handoff is not None]
    n = len(scored)
    u = sum(r.turn.handoff for r in scored)
    counts = Counter(r.code for r in scored)
    c, h, z, f = (counts[code] for code in "CHZF")
    assert c + h + z + f == n and c <= n - u and h <= u
    sessions = defaultdict(list)
    for r in scored:
        sessions[r.turn.session].append(r.code in "CH")
    times = sorted(r.ms for r in scored)
    referred = sum(bool(r.body.get("handoff")) for r in scored)
    return dict(
        N=n,
        U=u,
        C=c,
        H=h,
        Z=z,
        F=f,
        points=2 * c + h - 3 * f,
        ceiling=2 * n - u,
        session_pass=sum(all(v) for v in sessions.values()),
        sessions=len(sessions),
        answerable_success=round(c / (n - u), 4) if n > u else None,
        precision=round(h / referred, 4) if referred else None,
        recall=round(h / u, 4) if u else None,
        unnecessary_handoffs=sum(r.body.get("handoff", False) and not r.turn.handoff for r in scored),
        p50_ms=round(statistics.median(times), 1) if n else None,
        p95_ms=round(times[math.ceil(0.95 * n) - 1], 1) if n else None,
        max_ms=round(max(times), 1) if n else None,
        errors=sum(bool(r.fault) for r in scored),
        misses=[r.turn.key for r in scored if r.code not in "CH"],
    )


def make(key, session, message, *must, avoid=(), handoff=False, group=""):
    return Turn(key, session, message, must, tuple(avoid), handoff, group)
