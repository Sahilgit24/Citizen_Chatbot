"""Answer layer: understands the question, then reframes API data into the answer.

Pipeline for one question:
  1. understand() – match the question against every guide's example questions
                    and pick the closest. This decides both which API to call
                    and how to answer. It copes with other wordings, synonyms
                    and spelling mistakes (see "How matching works" below).
  2. prepare      – optional step named by the guide: filter, sort, group or
                    clean the records (e.g. sort toilets by distance).
  3. render()     – drop hidden fields, then fill the guide's templates.

The knowledge lives in data/rag/:
  answer_guides.json  example questions + how each answer should read
  synonyms.json       other words citizens use for the same thing
Editing those files changes behaviour without touching code or restarting.

How matching works: each word is lower-cased, plurals are dropped, synonyms
are mapped to one word ("grievance" -> "complaint"), and a misspelled word is
corrected to the closest known word ("avaliable" -> "available"). The question
is then compared with every example question, giving rarer words more weight
(TF-IDF cosine). No model is involved, so the same question always gives the
same answer.
"""
import difflib
import html
import json
import math
import re
from functools import lru_cache
from pathlib import Path
from string import Formatter
from typing import Any, Callable

RAG_DIR = Path(__file__).resolve().parent.parent / "data" / "rag"
GUIDES_PATH = RAG_DIR / "answer_guides.json"
SYNONYMS_PATH = RAG_DIR / "synonyms.json"

NO_DATA = "No information was found."
# Below this match score the chatbot says it is not sure and suggests questions.
MIN_SCORE = 0.3
NEAR_ME = re.compile(r"\b(near|nearest|nearby|closest|close|around|paas)\b", re.IGNORECASE)
# Matches A+, B-, AB+, O-, "O positive", "AB negative" ...
BLOOD_GROUP = re.compile(r"(?<![a-z])(ab|a|b|o)\s*(\+|-|positive\b|negative\b|pos\b|neg\b)", re.IGNORECASE)
RESOLVED = {"resolved", "closed", "completed"}
STOPWORDS = {
    "a", "an", "the", "is", "are", "am", "was", "were", "be", "i", "me", "my", "mine", "we", "our",
    "you", "your", "it", "its", "can", "could", "do", "does", "did", "will", "would", "should",
    "show", "what", "whats", "where", "which", "who", "how", "there", "any", "some", "all", "of",
    "to", "for", "in", "on", "at", "by", "with", "about", "please", "pls", "plz", "give", "tell",
    "find", "this", "that", "these", "those", "right", "now", "and", "or", "if", "so", "want",
    "need", "know", "see", "get", "has", "have", "been", "still", "yet", "hai", "kya", "ka", "ki",
    "ke", "mera", "meri", "mere", "batao", "dikhao", "hi", "hello", "sir", "madam",
    "anyone", "someone", "somebody", "anybody", "here", "up", "s", "t",
}

STOPWORD_LIST = sorted(w for w in STOPWORDS if len(w) > 3)

# Where each API keeps its records in the response.
RECORDS_FIELD = {
    "grievance_types": "grievanceTypeList",
    "grievance_status": "grievanceList",
    "garbage_vehicles": "data",
    "toilets": "toiletLocDetails",
    "blood_donors": "bloodDonorDetails",
    "city_info": "cityInfoDetails",
    "how_to_reach": "howToReachData",
    "district_list": "districtList",
}


# ---------- knowledge base ----------

def _mtime(path: Path) -> float:
    return path.stat().st_mtime if path.exists() else 0.0


@lru_cache(maxsize=4)
def _load(guides_mtime: float, synonyms_mtime: float) -> dict:
    """Build the index once per version of the knowledge files."""
    raw_guides = json.loads(GUIDES_PATH.read_text(encoding="utf-8"))
    guides = raw_guides["guides"]
    raw = json.loads(SYNONYMS_PATH.read_text(encoding="utf-8")) if SYNONYMS_PATH.exists() else {}
    synonyms = {}
    for canonical, variants in raw.items():
        if canonical.startswith("_"):
            continue
        synonyms[canonical] = canonical
        for variant in variants:
            synonyms[variant.lower()] = canonical

    kb = {"guides": guides, "synonyms": synonyms, "vocab": set(synonyms)}
    kb["small_talk"] = [
        {**entry, "words": {w.lower() for w in entry.get("words", [])}}
        for entry in raw_guides.get("small_talk", [])
    ]
    # First pass collects the vocabulary, so the second can fix typos against it.
    for guide in guides:
        for example in guide.get("examples", []):
            kb["vocab"].update(_tokens(example, kb, fuzzy=False))
    kb["vocab_list"] = sorted(kb["vocab"])

    docs = [(g, [_tokens(e, kb) for e in g.get("examples", [])]) for g in guides]
    df: dict[str, int] = {}
    for _, examples in docs:
        for word in set().union(*examples) if examples else set():
            df[word] = df.get(word, 0) + 1
    kb["idf"] = {w: math.log(1 + len(docs) / c) for w, c in df.items()}
    kb["docs"] = docs
    return kb


def knowledge() -> dict:
    """Rebuilds automatically when either knowledge file is edited."""
    return _load(_mtime(GUIDES_PATH), _mtime(SYNONYMS_PATH))


def load_guides() -> list[dict]:
    return knowledge()["guides"]


def _canonical(word: str, kb: dict, fuzzy: bool) -> str | None:
    if word in STOPWORDS:
        return None
    synonyms, vocab = kb["synonyms"], kb["vocab"]
    candidates = [word]
    if len(word) > 3 and word.endswith("es"):
        candidates.append(word[:-2])
    if len(word) > 3 and word.endswith("s"):
        candidates.append(word[:-1])
    for c in candidates:
        if c in synonyms:
            return synonyms[c]
    for c in candidates:
        if c in vocab:
            return c
    if fuzzy and len(word) > 3:
        # A typo changes at most about one letter's worth of length ("toilit", "garbge"),
        # so "weather" is not corrected to "water".
        for match in difflib.get_close_matches(word, kb["vocab_list"], n=3, cutoff=0.8):
            if abs(len(match) - len(word)) <= 1:
                return synonyms.get(match, match)
        # A misspelled filler word ("whcih", "wehre") is dropped like the word itself.
        if difflib.get_close_matches(word, STOPWORD_LIST, n=1, cutoff=0.8):
            return None
    return word


def _tokens(text: str, kb: dict, fuzzy: bool = True) -> set[str]:
    out = set()
    for word in re.findall(r"[a-z]+", text.lower()):
        canonical = _canonical(word, kb, fuzzy)
        if canonical and canonical not in STOPWORDS:
            out.add(canonical)
    return out


def blood_group(message: str) -> str | None:
    match = BLOOD_GROUP.search(message)
    if not match:
        return None
    sign = "+" if match.group(2).lower() in ("+", "positive", "pos") else "-"
    return match.group(1).upper() + sign


def _condition_met(condition: str | None, message: str) -> bool:
    if condition == "blood_group":
        return blood_group(message) is not None
    if condition == "near_me":
        return bool(NEAR_ME.search(message))
    return True


def _similarity(question: set[str], example: set[str], idf: dict[str, float]) -> float:
    if not question or not example:
        return 0.0

    def weight(word: str) -> float:
        # Words no guide uses still count against the match.
        return idf.get(word, 1.0) ** 2

    shared = sum(weight(w) for w in question & example)
    return shared / math.sqrt(sum(map(weight, question)) * sum(map(weight, example)))


def understand(message: str, api_name: str | None = None) -> list[tuple[float, dict]]:
    """Rank guides for this question, best first. Limit to one API if given.

    A guide with a "when" condition (e.g. the message names a blood group) is
    only considered when the condition holds, and then gets a small boost.
    """
    kb = knowledge()
    question = _tokens(message, kb)
    ranked = []
    for guide, examples in kb["docs"]:
        if api_name and guide["api"] != api_name:
            continue
        if not _condition_met(guide.get("when"), message):
            continue
        score = max((_similarity(question, ex, kb["idf"]) for ex in examples), default=0.0)
        if guide.get("when") and score > 0:
            score += 0.1
        ranked.append((score, guide))
    ranked.sort(key=lambda pair: pair[0], reverse=True)
    return ranked


def small_talk(message: str) -> dict | None:
    """Greetings, thanks and "help": answered when every word of the message is one of an entry's words."""
    words = re.findall(r"[a-z]+", message.lower())
    if not words:
        return None
    for entry in knowledge()["small_talk"]:
        if all(w in entry["words"] for w in words):
            return entry
    return None


def retrieve(api_name: str, message: str) -> dict | None:
    """Best guide within one API (used when the API is already known)."""
    ranked = understand(message, api_name)
    return ranked[0][1] if ranked else None


def suggestions(message: str, limit: int = 3) -> list[str]:
    """Example questions from the closest guides, for "did you mean" replies."""
    seen, out = set(), []
    for score, guide in understand(message):
        if score <= 0 or not guide.get("api") or guide["api"] in seen:
            continue
        seen.add(guide["api"])
        out.append(guide["examples"][0])
        if len(out) == limit:
            break
    return out


# ---------- prepare steps ----------

def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle (haversine) distance in kilometres."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(a))


def _plain_text(value: Any) -> str:
    """Strip HTML tags (city info is returned as HTML) and tidy whitespace."""
    text = html.unescape(re.sub(r"<[^>]+>", " ", str(value or "")))
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"\s+([.,;:!?])", r"\1", text)


def _cleanliness_only(records, ctx):
    clean = [r for r in records if "clean" in str(r.get("categoryNameEn", "")).lower()]
    return clean or records


def _match_issue(records, ctx):
    """Find the complaint issue (or category) that fits the problem described, and list it first."""
    kb = knowledge()
    question = _tokens(ctx["message"], kb)

    # An issue fits only if the question has every word of its name ("not" may be
    # left out, as in "nobody picked up the garbage"). Sharing "street" and "not"
    # does not make "street light not working" a "Street not swept" issue.
    fits = []
    for r in records:
        for issue in r.get("issues") or []:
            name = issue.get("issueNameEn") if isinstance(issue, dict) else None
            words = _tokens(name, kb) - {"not"} if name else set()
            if words and words <= question:
                fits.append((_similarity(question, _tokens(name, kb), kb["idf"]), name, r))
    fits.sort(key=lambda item: item[0], reverse=True)

    best = None
    if fits and (len(fits) == 1 or fits[0][0] > fits[1][0]):
        _, name, best = fits[0]
        ctx["match_line"] = f'This sounds like "{name}" under {best.get("categoryNameEn", "complaints")}.\n'
    else:
        # Otherwise a category fits if the question has its main (last) word: "toilet" for "Public Toilet".
        def main_word(r):
            words = re.findall(r"[a-z]+", str(r.get("categoryNameEn", "")).lower())
            return _canonical(words[-1], kb, fuzzy=False) if words else None
        candidates = [r for r in records if main_word(r) in question]
        if len(candidates) == 1:
            best = candidates[0]
            ctx["match_line"] = f'This fits the {best.get("categoryNameEn", "")} category.\n'
    if best is not None:
        records = [best] + [r for r in records if r is not best]
    return records


def _resolution(records, ctx):
    for r in records:
        status = str(r.get("status", "")).strip()
        r["resolved_text"] = "Yes, resolved" if status.lower() in RESOLVED else f"Not yet ({status or 'status unknown'})"
    return records


def _pending_only(records, ctx):
    return [r for r in records if str(r.get("status", "")).strip().lower() not in RESOLVED]


def _latest_only(records, ctx):
    # The status API is assumed to return the latest complaint first.
    return records[:1]


# "near Sealdah station", "in Salt Lake", "at Esplanade": the question names a place.
PLACE_WORDS = re.compile(r"\b(near|nearby|at|in|around|beside|opposite|behind|paas|close to|next to)\b", re.IGNORECASE)


def _filter_place(records, ctx):
    """If the question names a place, keep the records whose name or address mention it.

    Words that the guides for this API use anyway ("public", "toilet", "near",
    "location"...) are not place words, so "nearest public toilet" is not a place
    search but "toilet near Kolkata station" is (it matches "Sealdah Station").
    """
    if not PLACE_WORDS.search(ctx["message"]):
        return records
    kb = knowledge()
    generic = {"city"}
    for guide, examples in kb["docs"]:
        if guide["api"] == ctx["guide"]["api"]:
            for example in examples:
                generic |= example
    place = _tokens(ctx["message"], kb) - generic
    if not place:
        return records

    scored = []
    for r in records:
        words = _tokens(" ".join(str(v) for v in r.values() if isinstance(v, str)), kb, fuzzy=False)
        score = sum(kb["idf"].get(w, 1.0) for w in place & words)
        if score > 0:
            scored.append((score, r))
    if scored:
        scored.sort(key=lambda pair: pair[0], reverse=True)
        ctx["place_found"] = True
        ctx["intro_override"] = ctx["guide"].get("place_intro")
        return [r for _, r in scored]
    ctx["extra_note"] = ctx["guide"].get("place_not_found")
    return records


def _sort_by_distance(records, ctx):
    records = _filter_place(records, ctx)
    if ctx.get("place_found"):
        # The citizen asked about a named place, not where they are now.
        return records
    location = ctx.get("location")
    if not location:
        ctx["extra_note"] = ctx.get("extra_note") or ctx["guide"].get("no_location")
        return records
    with_coords, without = [], []
    for r in records:
        lat, lon = r.get("latitude"), r.get("longitude")
        if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
            r["distance_km"] = f"{_distance_km(location[0], location[1], lat, lon):.1f}"
            with_coords.append(r)
        else:
            without.append(r)
    if not with_coords:
        ctx["extra_note"] = "The API did not return coordinates for these toilets, so distance cannot be calculated."
    with_coords.sort(key=lambda r: float(r["distance_km"]))
    return with_coords + without


def _group_by_blood_group(records, ctx):
    groups: dict[str, list[str]] = {}
    for r in records:
        name = r.get("bD_Name") or "Donor"
        label = f"{name} ({r['bD_District']})" if r.get("bD_District") else name
        groups.setdefault(str(r.get("bD_BGType") or "Not given").strip(), []).append(label)
    ctx["total"] = len(records)
    return [{"group": g, "count": len(n), "names": ", ".join(n)} for g, n in sorted(groups.items())]


def _filter_blood_group(records, ctx):
    wanted = blood_group(ctx["message"])
    ctx["group"] = wanted
    return [r for r in records if str(r.get("bD_BGType", "")).strip().upper() == wanted]


# Words that only say "about the city" and do not narrow down which paragraph to show.
CITY_GENERIC = {"city", "information", "fact", "facts"}


def _html_to_text(records, ctx):
    """Turn city info HTML into text, and keep only the paragraphs that answer the question.

    "Capital of West Bengal" shows the paragraph that mentions the capital.
    "Tell me about my city" (no specific words) shows every paragraph.
    """
    for r in records:
        r["text"] = _plain_text(r.get("cityinfo"))
        r.setdefault("title", r.get("cityAttraction") or "City")
    records = [r for r in records if r["text"]]

    kb = knowledge()
    focus = _tokens(ctx["message"], kb) - CITY_GENERIC
    if not focus or not records:
        return records
    scored = []
    for r in records:
        words = _tokens(f"{r['title']} {r['text']}", kb, fuzzy=False)
        score = sum(kb["idf"].get(w, 1.0) for w in focus & words)
        scored.append((score, r))
    matching = [r for score, r in sorted(scored, key=lambda p: p[0], reverse=True) if score > 0]
    if matching:
        return matching
    ctx["city_intro"] = "I couldn't find that in the city information. Here is what is available:\n"
    return records


def _travel_modes(records, ctx):
    labels = (("byRoad", "By road"), ("byTrain", "By train"), ("byAir", "By air"))
    data = records[0] if records else {}
    return [{"mode": label, "text": data[field]} for field, label in labels if data.get(field)]


PREPARE: dict[str, Callable[[list, dict], list]] = {
    "cleanliness_only": _cleanliness_only,
    "match_issue": _match_issue,
    "resolution": _resolution,
    "pending_only": _pending_only,
    "latest_only": _latest_only,
    "sort_by_distance": _sort_by_distance,
    "filter_place": _filter_place,
    "group_by_blood_group": _group_by_blood_group,
    "filter_blood_group": _filter_blood_group,
    "html_to_text": _html_to_text,
    "travel_modes": _travel_modes,
}


# ---------- rendering ----------

def _records(api_name: str, payload: Any) -> list[dict]:
    if api_name == "zone_list":
        # The JSON wrapper is not documented: accept a bare list or any list inside.
        if isinstance(payload, list):
            data = payload
        elif isinstance(payload, dict):
            data = next((v for v in payload.values() if isinstance(v, list)), [])
        else:
            data = []
    else:
        data = payload.get(RECORDS_FIELD.get(api_name, ""), []) if isinstance(payload, dict) else []
        if isinstance(data, dict):
            data = [data]
    records = [dict(r) for r in data if isinstance(r, dict)] if isinstance(data, list) else []

    if api_name == "grievance_types":
        for r in records:
            r["issue_names"] = ", ".join(i.get("issueNameEn") for i in r.get("issues", []) if i.get("issueNameEn"))
    return records


def _fill(template: str, fields: dict) -> str | None:
    """Fill a template, or return None if any field it uses is missing or empty."""
    names = [name for _, name, _, _ in Formatter().parse(template) if name]
    if any(fields.get(n) in (None, "") for n in names):
        return None
    return template.format_map(fields)


def _fill_loose(template: str | None, fields: dict) -> str:
    """For intros and notes: unknown fields become blank instead of failing."""
    if not template:
        return ""
    names = [name for _, name, _, _ in Formatter().parse(template) if name]
    return template.format_map({n: fields.get(n, "") for n in names})


def render(
    api_name: str,
    payload: Any,
    message: str = "",
    location: tuple[float, float] | None = None,
    guide: dict | None = None,
) -> dict:
    """Reframe one API response into the displayed answer. Returns answer + guide id."""
    guide = guide or retrieve(api_name, message)
    if not guide:
        return {"answer": NO_DATA, "guide": None}

    ctx: dict[str, Any] = {"message": message, "location": location, "guide": guide}
    records = _records(api_name, payload)

    hidden = set(guide.get("hide_fields", []))
    records = [{k: v for k, v in r.items() if k not in hidden} for r in records]

    if records and guide.get("prepare"):
        records = PREPARE[guide["prepare"]](records, ctx)
    ctx.setdefault("count", len(records))

    if not records:
        return {"answer": _fill_loose(guide.get("empty"), ctx) or NO_DATA, "guide": guide["id"]}

    lines = []
    for r in records:
        line = next((t for t in (_fill(tpl, {**ctx, **r}) for tpl in guide["item"]) if t), None)
        if line:
            lines.append(line)

    if not lines:
        fallback = _fill_loose(guide.get("item_fallback"), ctx) or NO_DATA
        return {"answer": fallback, "guide": guide["id"]}

    style = guide.get("style", "numbered")
    if style == "paragraphs":
        body = "\n\n".join(lines)
    elif style == "lines":
        body = "\n".join(lines)
    else:
        body = "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))

    intro = ctx.get("intro_override") or guide.get("intro")
    parts = [p for p in (_fill_loose(intro, ctx), body) if p]
    answer = "\n".join(parts)
    for extra in (ctx.get("extra_note"), _fill_loose(guide.get("tip"), ctx)):
        if extra:
            answer += "\n\n" + extra
    return {"answer": answer, "guide": guide["id"]}
