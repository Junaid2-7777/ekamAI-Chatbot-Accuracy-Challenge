"""Reject unresolved constraints before asserting a price, inventory cell or branch."""

import re

from support.evidence import require
from support.language import as_number, noun, tokens
from support.matching import _GRAMMAR
from support.structure import label

# Function words and explicit supported query operators. Domain values come from
# the eligible public label index. Never treat arbitrary adjectives as filler.
_FILLER = (
    frozenset(
        noun(t)
        for t in """
    about above active actual across affordable after all also alternative among an and another any anything
    anywhere are around as at available availability be before below best between both buy but by can
    cheapest cheaper choice class combined come compare comparison could currently did difference different
    do does each either else enough every exactly expensive fee find fitting for from get give got greater
    had has have having help here highest how i if in include including inclusive instead into is it
    its just kindly know less like list listed location look looking lowest many max maximum me meet min
    minimum more most much my near need next now of offer offered offering on one only option or other our
    out over per piece please pls plz provide remaining same select sell selling show slightly so still
    suggest tell than that the their them then there these they this those through to together today too
    total under unit up upto us versus want we what when where which will with within would yes you your
    range budget rs inr usd rupee k lakh lac thousand price priced cost how about worth rate tariff
    fee charge amount paying pay payable spend run for retail mrp sale deal discount discounted original
    save saving off regular final after deal stock have left remaining remain take count quantity number
    qty piece pc unit size store venue location shop branch office outlet showroom city area centre center
    lab campus library counter depot facility place anywhere all else across hours timing close open opening
    contact phone telephone extension public helpline reach call closing day weekly off shut working
    collection catalogue catalog option variant model category choice product item service course class workshop
    package plan session title book copy thing type group available active seat spot slot room ticket program
    how far away there today at least most less cheaper biggest biggest costliest larger smaller difference
    actually somewhere again too only instead for other in about also current now currently alt alternative remaining still
    selling buying have off are per each any option version range extra too know dollar enough every brand new range
    ki ke ka kya hai hain ho tha thi aap aapke aapka aapki batao bataiye bhi karo dekhna dikhao mujhe me mera meri mere
    liye aur se tak kam neeche niche zyada upar abhi ha milta milte milega milegi mil sakta chahie h
    kitna kuch kis want wale wala wali wala nahi kidhar hai sirf mein mai main wo woh ye yeh woh ab par pe iska uska isme iska
    hua hoga hogi dena chalega hoon option chahte ko inme isme usme unme unke unki unka paas yahan filhal kya toh to milti hota hoti hote dikha do sakte denge kar paunga milenge stock
    है हैं क्या का की के मुझे भी तो चाहिए मिलेगा में
    agar toh jo jin jinka jinki jinme jisme jiske jinke jahan jiska jab koi
    kisi bata de dein denge dijiye zara zarra saath uske iske uski iski
    hon sakti karte karta karti karun karu karoge karenge sakenge karna milta jaaye
    lagta lagte lagti lagega lagegi banega banegi banta banti
    le loon lena lene leta leti lete lenge lein chahunga kharidna kharidta
    hum hu hume aapki tum tumhare haan hui hoti rahe raha rahi
    mile milenge vaale vaala vaali usi unme
    hey hello hi ok okay alright thanks along
""".split()
    )
    | _GRAMMAR
)


def leftover(search, extra=()):
    return unbound(search.db, search.req, search.hits, extra)


def unbound(db, req, hits, extra=()):
    bound = {i for hit in hits.values() for i in hit.positions}
    allowed = set(extra)
    for s in db.shapes.values():
        if s.kind in {"offer", "site", "stock"}:
            allowed.update(noun(x) for x in tokens(label(s.relation.name)))
    for i, s in enumerate(req.parts):
        if i in bound or noun(s) in _FILLER or noun(s) in allowed:
            continue
        if as_number(s) is not None or re.fullmatch(r"\d+(?:x\d+)+", s):
            continue
        yield i, s


def check(search, extra=()):
    """Do not weaken a missing destination, feature or product into a broader named set."""
    req = search.req
    if (
        req.has("except|excluding|without|exclude|other than|not|nahi|neither|instead of")
        and "flag" not in search.hits
    ):
        require(req.has("not available|not in stock") and not req.has("except|without|exclude"))
    if req.has("book|place|reserve|buy") and req.has(
        "for me|please book|place an order|now book|reserve now"
    ):
        require(False)
    extra = set(extra)
    if req.has("effective price|effective cost"):
        choices = search.select()
        require(
            choices
            and all(
                o.for_role("price")
                and o.for_role("price")
                .field("price")
                .startswith(("effective_", "discounted_", "final_"))
                for o in choices
            )
        )
        extra.add("effective")
    if req.has("sab (?:batao|dikhao|bataiye|bata do)"):
        extra.add("sab")
    if (
        req.prior.operation == "stock"
        and search.frame.operation == "stock"
        and (
            req.has(
                "(?:pe|par|mein|me) kya situation hai|what s the situation (?:at|in)|what about (?:at|in)"
            )
            and any(h.positions for k, h in search.hits.items() if k in {"place", "city"})
        )
    ):
        extra.add("situation")
    if search.frame.operation == "stock" and req.has("both|dono") and req.has("total|combined"):
        extra.update({"dono", "mila", "milakar", "milake", "milkar"})
    if req.has("right now"):
        extra.add("right")
    if req.has("per kg") and req.has("stock") and search.subjects:
        choices = search.select()
        require(
            choices and all(str(o.pick("sell_unit", "sales_unit")).lower() == "per_kg" for o in choices)
        )
        extra.add("kg")
    if "label_size" in search.hits or (
        req.has("packs?")
        and search.subjects
        and all(
            str(o.pick("sell_unit", "unit_name")).casefold() in {"per_pack", "pack"}
            or re.search(
                r"\b\d+(?:[.]\d+)?\s*(?:kg|ml|g|l)\b", str(o.pick("size_tag", "size_label")), re.I
            )
            for o in search.select(eligible=False)
        )
    ):
        extra.update({"pack", "packet"})
    if req.has("lo") and req.has("entha"):
        extra.update({"lo", "entha"})
    if req.has("sellable|buyable") and any(
        s.kind == "offer" and s.candidates("enabled") for s in search.db.shapes.values()
    ):
        extra.update({"sellable", "buyable"})
    if req.has("pick up") and req.has("cost|price|total|how much|kitna"):
        extra.add("pick")
    if req.has("available for purchase|available for new orders"):
        extra.update({"purchase", "order", "right"})
    unresolved = list(leftover(search, extra))
    if not unresolved:
        return
    # A missing name or qualifier cannot be repaired by selecting the closest
    # same-category object. Keep this test after public exact/typo resolution.
    for i, word in unresolved:
        if i and req.parts[i - 1] in {
            "at",
            "near",
            "in",
            "from",
            "to",
            "on",
            "for",
            "with",
            "without",
            "except",
            "the",
        }:
            require(False)
        if len(word) > 2 and not word.isnumeric():
            require(False)
    require(len(unresolved) <= 1)
