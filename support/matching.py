"""Bind positive customer spans to scoped sets. A typo is never an ID correction."""

import re
from collections import defaultdict
from dataclasses import dataclass

from rapidfuzz.distance import DamerauLevenshtein

from support.dialogue import Frame
from support.evidence import require
from support.language import Request, noun, tokens

_GRAMMAR = set(
    """
    a an the for of from and with on to about at in that those it one is are by as this there your my or me
    all what cheapest cheapest cost fee order day how much where has per can other which have now you hi
    no only each yes want show each price please any option do new out off launch time day today for name
    seat seater door tier version variant size type how list cash best current available first last under
    stock branch store address shop outlet product catalog location item unit rate count total mrp discount
    delivery charges charge assembly warranty problem phone number details give detail site hour open close
    kitna hai hain ka ke ki me mein se kya aur bhi ji par tak most seat person people day change same
    agar toh koi wale wala wali kaha hai hoon sakta sakte milta milega hota hoga batao bata dikhao karo kaun
    mujhe mere meri mera kitni kitne main le loon bataiye jahan
""".split()
)
_FRAGMENT = set(
    """free session bundle garage spa lodging lodge hotel villa resort apartment room property gym factory showroom resort retreat print restaurant depot terminal salon club point station hub shop center centre city region school hospital restaurant cafe mall supermarket office campus college workshop venue academy hall house institute clinic cinemas cinema market theater theatre service desk plan studio course tour charging pack packet box bag bottle zone package hospital library facility movie film travel ticket registration trip program screen language gsm ml kg gm gram litre sheet park plaza center store program batch system road street building tower centre school seat power site weekly daily""".split()
)
# Comparator words like "least" are not typos in unrelated public names.
_NO_AUTOCORRECT = _GRAMMAR | set(
    "least fewer under above below within total latest earliest lowest highest costlier cheaper budget today price limit spend".split()
)
_QUANTITY_UNITS = frozenset(
    "adult bar bottle box carton child cm copy day g gm gram hour inch inr item jar kg litre ml month night of pack packet people person piece pouch pump refill rs rupee sachet seat sheet spray ticket tin tub tube unit vial".split()
)
_QUANTITY_LEADS = frozenset(
    "above below between buy inr least most need order rs rupee take than under want".split()
)
_PRIORITY = {
    "code": 12,
    "category": 10,
    "place": 9,
    "city": 9,
    "subject": 8,
    "size": 7,
    "colour": 6,
    "material": 5,
    "brand": 4,
    "feature": 3,
    "extra": 1,
}


@dataclass(frozen=True, slots=True)
class Hit:
    role: str
    utterance: str
    values: frozenset[int]
    positions: frozenset[int] = frozenset()


class Index:
    """An ephemeral index of public labels for one read. Indices never enter the user frame."""

    def __init__(self):
        self.terms = defaultdict(lambda: defaultdict(set))
        self.max_words = 0
        self.by_initial = defaultdict(set)

    def add(self, i: int, role: str, value, *, exact=False):
        if value is None or isinstance(value, bool):
            return
        raw = str(value)
        if not 0 < len(raw) <= 128:
            return
        original = tokens(raw)
        if role == "subject" and set(original) & {"colour", "colours"}:
            self.add(
                i,
                role,
                " ".join("color" if t in {"colour", "colours"} else t for t in original),
                exact=exact,
            )
        parts = tuple(noun(t) for t in original)
        if not 1 <= len(parts) <= 12:
            return
        for start in range(len(parts)):
            for end in range(start + 1, len(parts) + 1):
                phrase = parts[start:end]
                whole = len(phrase) == len(parts)
                if not whole and (
                    exact or role in {"code", "feature"} or any(t.isdigit() for t in phrase)
                ):
                    continue
                if (
                    not whole
                    and len(phrase) == 1
                    and (len(phrase[0]) < 3 or phrase[0] in _GRAMMAR or phrase[0] in _FRAGMENT)
                ):
                    continue
                if (
                    len(phrase) == 1
                    and phrase[0] in _GRAMMAR
                    and role not in {"size", "code", "feature", "category", "place"}
                ):
                    continue
                self.terms[phrase][role, whole].add(i)
                self.max_words = max(len(phrase), self.max_words)
                if (
                    len(phrase) == 1
                    and len(phrase[0]) >= 4
                    and role not in {"code", "place", "city"}
                    and phrase[0].isalpha()
                ):
                    self.by_initial[phrase[0][:1]].add(phrase[0])

    def exclude_place_fragments(self, words):
        """A shared product noun cannot select one shop by a fragment of its name."""
        self.exclude_fragments("place", words)

    def exclude_fragments(self, role, words):
        for word in words:
            self.terms.get((noun(word),), {}).pop((role, False), None)

    def _lookup(self, phrase: tuple[str, ...], role: str | None = None):
        if phrase == ("meeting",) and phrase not in self.terms and ("conference",) in self.terms:
            phrase = ("conference",)
        found = self.terms.get(phrase, {})
        # Public compound labels can be typed as two words. Do not loosen
        # reference or location matching. A stored phrase takes this same path.
        if (
            not found
            and len(phrase) == 2
            and all(len(t) >= 3 and t.isalpha() and t not in _GRAMMAR for t in phrase)
        ):
            found = {
                key: ids
                for key, ids in self.terms.get(("".join(phrase),), {}).items()
                if key[0] in {"subject", "category"}
            }
        fuzzy = False
        word = phrase[0]
        if (
            not found
            and len(phrase) == 1
            and word.isalpha()
            and len(word) >= 5
            and word not in _NO_AUTOCORRECT
        ):
            candidates = [
                v
                for v in self.by_initial.get(word[:1], ())
                if abs(len(v) - len(word)) <= 1
                and DamerauLevenshtein.distance(v, word, score_cutoff=1) == 1
            ]
            if len(candidates) == 1:
                found = self.terms[(candidates[0],)]
                fuzzy = True
        options = [
            ((0 if fuzzy else 2) + int(whole), _PRIORITY.get(r, 0), r, ids)
            for (r, whole), ids in found.items()
            if role in (None, r) and (not fuzzy or r != "code")
        ]
        return max(options, key=lambda x: x[:2]) if options else None

    def search(self, request: Request, frame: Frame, drop=()) -> tuple[dict[str, Hit], Frame]:
        raw = request.parts
        words = tuple(noun(w) for w in raw)
        if "meeting" in words and ("meeting",) not in self.terms and ("conference",) in self.terms:
            words = tuple("conference" if t == "meeting" else t for t in words)
        candidates = []
        for a in range(len(words)):
            for b in range(a + 1, min(a + max(2, self.max_words), len(words)) + 1):
                phrase = words[a:b]
                matched = self._lookup(phrase)
                if matched:
                    quality, priority, role, ids = matched
                    # A count or a budget can accidentally equal an internal
                    # family code. A numeric code must not swallow its unit.
                    if (
                        role == "code"
                        and len(phrase) == 1
                        and phrase[0].isdigit()
                        and (
                            (b < len(words) and words[b] in _QUANTITY_UNITS)
                            or (a and words[a - 1] in _QUANTITY_LEADS)
                        )
                    ):
                        continue
                    if (
                        a
                        and role == "size"
                        and (
                            (phrase == ("m",) and words[a - 1] == "i")
                            or (
                                phrase == ("s",)
                                and words[a - 1]
                                in {"what", "when", "where", "that", "it", "here", "there", "how"}
                            )
                        )
                    ):
                        continue
                    if (
                        a
                        and role in {"size", "subject"}
                        and phrase[0]
                        in {
                            "g",
                            "gm",
                            "gram",
                            "kg",
                            "ml",
                            "litre",
                            "liter",
                            "inch",
                            "gb",
                            "gsm",
                            "sheet",
                        }
                        and re.fullmatch(r"\d+(?:\.\d+)?", words[a - 1])
                    ):
                        continue
                    if (
                        role == "place"
                        and quality < 3
                        and len(phrase) == 1
                        and not (a and words[a - 1] in {"in", "at", "from", "near", "the"})
                        and not (b < len(words) and words[b] in {"store", "shop", "branch", "outlet"})
                        and (alt := self._lookup(phrase, "subject"))
                        and alt[0] >= quality
                    ):
                        quality, priority, role, ids = alt
                    if a and phrase == ("heavy",) and words[a - 1] == "how":
                        continue
                    if (
                        role == "place"
                        and len(phrase) == 1
                        and len(phrase[0]) == 1
                        and not (
                            a
                            and words[a - 1]
                            in {
                                "lab",
                                "site",
                                "centre",
                                "center",
                                "branch",
                                "station",
                                "at",
                                "in",
                                "location",
                                "depot",
                                "store",
                                "outlet",
                                "counter",
                            }
                        )
                    ):
                        continue
                    positions = frozenset(range(a, b))
                    hit = Hit(role, " ".join(raw[a:b]), frozenset(ids), positions)
                    candidates.append((b - a, quality, priority, hit))
        used = set()
        hits: dict[str, Hit] = {}
        for _, _, _, hit in sorted(candidates, key=lambda x: x[:3], reverse=True):
            if (
                hit.utterance
                in {"remote", "online", "available", "recliner", "non", "active", "premium"}
                and hit.role == "subject"
                and not hit.positions == frozenset(range(len(words)))
                and request.has(r"is (?:it|that|this)|does (?:it|that|this)")
                and (frame.get("match_subject") or not request.prior.topic)
            ):
                continue
            if used & hit.positions:
                continue
            existing = hits.get(hit.role)
            if existing:
                overlap = existing.values & hit.values
                if not overlap and request.has(r"or|and|ya|aur|versus|vs|compare|between"):
                    # A union can be answered on this turn. Don't pretend the first choice was unique.
                    hit = Hit(
                        hit.role,
                        existing.utterance + " | " + hit.utterance,
                        existing.values | hit.values,
                        existing.positions | hit.positions,
                    )
                else:
                    require(overlap)
                    hit = Hit(
                        hit.role,
                        existing.utterance + " & " + hit.utterance,
                        overlap,
                        existing.positions | hit.positions,
                    )
            hits[hit.role] = hit
            used.update(hit.positions)

        remove = set(drop)
        if hits.keys() & {"place", "city"}:
            remove.update({"place", "city"})
        if hits.keys() & {"subject", "code", "category"}:
            if not request.has(
                r"same|instead|rather|in that|there|what about|how about|and in|also|aur"
            ):
                remove.update(
                    {
                        "subject",
                        "category",
                        "code",
                        "colour",
                        "material",
                        "size",
                        "brand",
                        "extra",
                        "audience",
                        "fit",
                        "season",
                        "pack_unit",
                        "edition",
                        "level",
                        "region",
                        "mode",
                        "language",
                    }
                )
            if frame.get("posted") and request.has("us|that|those|of them|in those|the same"):
                remove -= {"language", "mode"}
            if "code" in hits:
                remove.update(
                    {
                        "subject",
                        "category",
                        "size",
                        "colour",
                        "material",
                        "brand",
                        "audience",
                        "fit",
                        "season",
                        "pack_unit",
                        "edition",
                        "level",
                        "region",
                        "mode",
                        "language",
                        "extra",
                    }
                )
        for key, v in frame.slots:
            if key.startswith("match_"):
                role = key[6:]
                if role in remove:
                    frame = frame.edit(**{key: None})
                elif role not in hits:
                    chosen = None
                    for item in re.split(r" ([|&]) ", v):
                        if item in {"|", "&"}:
                            op = item
                            continue
                        m = self._lookup(tuple(noun(t) for t in item.split()), role)
                        require(m)
                        ids = frozenset(m[3])
                        if chosen is None:
                            chosen = ids
                        else:
                            chosen = (chosen | ids) if op == "|" else chosen & ids
                    require(chosen)
                    hits[role] = Hit(role, v, chosen)
        for role, hit in hits.items():
            frame = frame.edit(**{f"match_{role}": hit.utterance})
        return hits, frame
