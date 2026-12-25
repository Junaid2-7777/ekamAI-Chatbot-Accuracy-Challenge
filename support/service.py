"""Turn coordinator. Only a validated answer can publish changed user constraints."""

from support.contracts import REFER, Reply
from support.dialogue import EMPTY, Frame
from support.evidence import Missing
from support.language import Request, blocked, parse
from support.market import Search
from support.reader import Data
from support.sources import Registry, Session, Source
from support.stock import availability


async def answer(conn, cat, req: Request) -> tuple[Reply, Frame]:
    data = Data(cat)
    if req.operation in {"custom", "launch", "delivery_time"}:
        raise Missing()
    stock = req.operation == "stock" or req.prior.operation == "stock"
    await data.public(conn, stock=stock)
    search = Search.bind(data, req)
    if not search.subjects:
        return search.locations(), search.frame
    if search.frame.operation == "stock":
        return availability(search), search.frame
    return search.catalog(), search.frame


async def respond(
    registry: Registry, source: Source, session: Session, message: str, interpreter=None
) -> Reply:
    if blocked(message):
        session.frame = None
        return REFER
    try:
        request = parse(message, session.frame or EMPTY)
        if interpreter is not None:
            request = await interpreter.interpret(request)
        response, frame = await registry.read(source, lambda c, cat: answer(c, cat, request))
        session.frame = frame
        return response
    except Missing:
        return REFER
