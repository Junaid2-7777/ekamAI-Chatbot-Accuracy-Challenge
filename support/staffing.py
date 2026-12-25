"""Only an explicit aggregate field at a public location can answer a staffing question."""

import json
from dataclasses import replace

from support import relevance
from support.dialogue import Frame
from support.evidence import number, qty, reply, require
from support.language import as_number
from support.market import Search, add_sites, site_label
from support.matching import Index

_COUNTS = (
    "total_staff",
    "staff_count",
    "num_staff",
    "number_of_staff",
    "employee_count",
    "number_of_employees",
    "total_employees",
    "staff_headcount",
)
_WORDS = set(
    "staff headcount employee personnel staffing work working sum combined biggest smallest fewest most minimum maximum least together total member across all only just overall employs combined have employ how branch store usual add plus shop these those now three and them".split()
)


def _count(site):
    n = number(site.pick(*_COUNTS))
    require(n >= 0 and n == int(n))
    return n


def answer(data, req):
    direct = req.has("employees?|staff|headcount|staffing|personnel")
    if not direct and not (
        req.prior.topic == "staff"
        and req.has("sum|combined|total|together|and|aur|what about|how about|all|also")
    ):
        return None
    if direct:
        require(
            req.has(
                "how many|number of|count|headcount|total|most|highest|lowest|fewest|least|kitna|maximum|minimum|combined|sum"
            )
        )
    require(
        not req.has(
            "names?|contact|phone|notes?|profile|list|available|today|currently|scheduled|now|identity|address|number at|salary|hiring|last|yesterday|next|inactive|shift|manager|who"
        )
    )
    index = Index()
    sites = data.rows("site")
    require(sites)
    add_sites(index, sites)
    hits, selection = index.search(req, Frame())
    view = Search(data, req, [], sites, hits, selection, None, 1)
    require(not list(relevance.leftover(view, _WORDS)) and not hits.keys() - {"city", "place"})
    scopes = json.loads(req.prior.get("scopes", "[]")) if req.prior.topic == "staff" else []
    if hits:
        if direct and not req.has("also|and in|what about|how about|aur"):
            scopes = []
        scope = dict(selection.slots)
        if scope not in scopes:
            scopes.append(scope)
        require(len(scopes) <= 8)
        places = view.places()
    elif not direct and req.has("both|all|them|those|together|combined"):
        require(scopes)
        bound = set()
        for scope in scopes:
            previous, _ = index.search(replace(req, parts=(), q=""), Frame().edit(**scope))
            rows = Search(data, req, [], sites, previous, Frame(), None, 1).places()
            require(rows)
            bound.update(rows)
        places = list(bound)
        for w in req.parts:
            if (n := as_number(w)) is not None:
                require(n == len(places))
        if req.has("both"):
            require(len(places) == 2)
    else:
        require(direct and req.has("stores|shops|branches|locations|sites|which|all|across"))
        places = sites
        scopes = []
    require(places and all(s.active() for s in places))
    ranking = req.has("most|highest|largest|lowest|fewest|maximum|minimum|least")
    if ranking:
        extreme = min if req.has("lowest|fewest|minimum|least") else max
        target = extreme(_count(s) for s in places)
        places = [s for s in places if _count(s) == target]
    lines = sorted(f"{site_label(s)} has {qty(_count(s))} staff" for s in places)
    require(len(set(lines)) == len(lines))
    if len(places) > 1 and not ranking:
        lines.insert(0, f"The combined staff count is {qty(sum(_count(s) for s in places))}")
    return reply(". ".join(lines)), Frame("staff", "count").edit(
        scopes=json.dumps(scopes, ensure_ascii=False)
    )
