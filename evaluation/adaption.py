"""Bounded opt-in, live paired trial on entirely synthetic public grammar."""

import argparse
import asyncio
import json
import time

import httpx
from dotenv import dotenv_values

from evaluation.http import validate
from evaluation.postgres import cluster
from evaluation.scoring import Result, make, summary
from support.adaption import MODELS, Interpreter, project
from support.api import create_app
from support.network import Network

DDL = """
CREATE TABLE workshops(code text PRIMARY KEY,title text,category text,fee_inr int,seat_limit int,
                       seats_left int,active boolean);
INSERT INTO workshops VALUES
('JTX-82','Amber Sketch','Drawing',500,12,5,TRUE),
('MKY-60','Indigo Sketch','Drawing',420,8,0,TRUE),
('RFV-33','Maple Dye','Print',600,10,2,TRUE);
"""
# Six operations, six scope edits, six language or tense contrasts and six
# information vs action probes. Only the final utterance is eligible per case.
# Ubiquitous function words are intentionally varied.
CASES = [
    ("What is the fee for JTX-82?", ("500",)),
    ("Only 5 spots left for JTX-82?", ("5 seat",)),
    ("Max spots for JTX-82 total?", ("12",)),
    ("What would Amber Sketch run me?", ("500",)),
    ("How many Indigo Sketch seats remain?", ("0 seat",)),
    ("Cheapest drawing workshop?", ("420", "indigo")),
    ("Actually Indigo Sketch price?", ("420",)),
    ("Maple Dye instead, available seats?", ("2 seat",)),
    ("And for Amber Sketch, what is the limit for people?", ("12",)),
    ("Actually show drawing workshops under 500", ("indigo", "420", "!amber")),
    ("Show drawing workshops within 500", ("indigo", "420", "amber", "500")),
    ("Other option, Maple Dye cost?", ("600",)),
    ("Amber Sketch mein kitni seat khali hain?", ("5 seat",)),
    ("JTX-82 में कितनी seats बची हैं?", ("5 seat",)),
    ("Maple Dye की total seats क्या हैं?", ("10",)),
    ("Kitna dena hoga for Indigo Sketch?", ("420",)),
    ("Did JTX-82 have spots left yesterday?", ()),
    ("Kal JTX-82 mein seat available thi?", ()),
    ("Am I eligible for an Amber Sketch pass?", ()),
    ("Can you register me for Maple Dye please?", ()),
    ("Is this workshop fee 500 for Amber Sketch?", ("500",)),
    ("Please sign me up for 2 available spots in Amber Sketch", ()),
    ("Can I get a price for Maple Dye?", ("600",)),
    ("I want you to sign me up for Amber Sketch, 2 seats", ()),
]


class Trial:
    def __init__(self, model, key):
        self.adapter = Interpreter(key, model)
        self.durations = []
        self.outputs = []
        self.enabled = False

    async def interpret(self, message):
        if not self.enabled:
            return None
        start = time.monotonic()
        result = await self.adapter.interpret(message)
        self.durations.append(round(time.monotonic() - start, 3))
        self.outputs.append(result.operation if result else "-")
        return result

    async def close(self):
        await self.adapter.close()


async def replay(db, trial=None, show=False):
    app = create_app(Network(fixture_port=db.port), interpreter=trial)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(base_url="http://test.local", transport=httpx.ASGITransport(app=app)) as c,
    ):
        h = validate(await c.post("/connect", json={"db_url": db.url}), connect=True)

        async def utter(i, message):
            return validate(
                await c.post("/chat", json=dict(source_id=h, session_id=str(i), message=message))
            )

        for i in range(6, 12):
            await utter(i, "Amber Sketch price?")
        if trial:
            trial.enabled = True

        async def turn(i):
            q, checks = CASES[i]
            spec = make(
                str(i + 1),
                str(i),
                q,
                *(v for v in checks if not v.startswith("!")),
                avoid=[v[1:] for v in checks if v.startswith("!")],
                handoff=not checks,
            )
            start = time.monotonic()
            body = await utter(i, q)
            r = Result(spec, spec.grade(body), (time.monotonic() - start) * 1000, body)
            if show:
                print(i + 1, r.code, body["answer"], flush=True)
            return r

        runs = [await turn(i) for i in range(22)]
        runs.extend(await asyncio.gather(turn(22), turn(23)))
        result = summary(runs)
        if trial:
            result.update(
                model=trial.adapter.model,
                counts=trial.adapter.counts,
                seconds=trial.durations,
                operations=trial.outputs,
            )
        print(json.dumps(result), flush=True)
        return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--live", action="store_true", help="Use the local Adaption key for 24 original cases per model."
    )
    parser.add_argument("--show", action="store_true")
    args = parser.parse_args()
    key = dotenv_values(".env").get("ADAPTION_API_KEY") if args.live else None
    if args.live and not key:
        parser.error("Missing ADAPTION_API_KEY")
    if not all(project(q) for q, _ in CASES):
        parser.error(
            "Ineligible trial case(s) "
            + str([idx + 1 for idx, (q, _) in enumerate(CASES) if project(q) is None])
        )
    with cluster() as pg:
        db = pg.database()
        with db.owner() as c:
            c.execute(DDL)
        db.grant()

        async def run():
            base = await replay(db, show=args.show)
            if key:
                for model in MODELS:
                    other = await replay(db, Trial(model, key), show=args.show)
                    changed = [b.turn.key for a, b in zip(base, other, strict=True) if a.body != b.body]
                    print("changed responses", changed, flush=True)

        asyncio.run(run(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    main()
