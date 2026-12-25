"""Exercises one temporary source, including changes committed between HTTP turns."""

from evaluation.http import chat, connect


class Desk:
    def __init__(self, pg, c, ddl):
        self.db = pg.database()
        self.change(ddl)
        self.db.grant()
        self.h = connect(c, self.db)
        self.client = c
        self.sid = 0

    def change(self, ddl):
        with self.db.owner() as db:
            db.execute(ddl)

    def ask(self, q, *must, avoid=(), same=False, refer=False):
        if not same:
            self.sid += 1
        r = chat(self.client, self.h, str(self.sid), q)
        s = r["answer"].casefold().replace(",", "")
        assert r["handoff"] is refer, (q, s)
        assert all(v.casefold() in s for v in must), (q, s)
        assert not any(v.casefold() in s for v in [*avoid, "canary"]), (q, s)
        return s

    def deny(self, q, same=False):
        return self.ask(q, refer=True, same=same)
