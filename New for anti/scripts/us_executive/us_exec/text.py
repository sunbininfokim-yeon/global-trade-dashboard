"""Text helpers shared by every engine: cleaning, sentences, department mentions, money clauses.

A department is attached to a document only through a sentence that names it,
and that sentence is kept as the evidence the screen shows.
"""
from __future__ import annotations

import html
import json
import re
from pathlib import Path
from typing import Dict, List, Optional

CONFIG = Path(__file__).resolve().parent.parent / "config"
DEPARTMENTS: List[dict] = json.loads((CONFIG / "departments.json").read_text("utf-8"))["departments"]
BY_ID = {d["id"]: d for d in DEPARTMENTS}

_ABBR = re.compile(r"\b(U\.S\.C|U\.S|D\.C|No|Nos|Sec|Secs|Pub|Stat|Fed|Reg|Inc|Mr|Ms|Mrs|Dr|Gen|Sen|Rep|H\.R|et seq|e\.g|i\.e|v|vs|para|art|[A-Z])\.(?=\s)")


def clean(value: str) -> str:
    value = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", value or "")
    value = re.sub(r"(?i)</(p|div|li|h\d|tr)>|<br\s*/?>", ". ", value)
    value = html.unescape(re.sub(r"<[^>]+>", " ", value))
    value = re.sub(r"\s+", " ", value)
    value = re.sub(r"\s+([.,;:])", r"\1", value)
    return re.sub(r"([.:;,!?])(?:\s*\.)+", r"\1", value).strip()


def fr_text(raw: str) -> str:
    """Federal Register raw text: drop page furniture, rejoin hyphenated lines."""
    raw = html.unescape(re.sub(r"<[^>]+>", "", raw))
    raw = re.sub(r"(?m)^\[\[Page [^\]]*\]\]\s*$", " ", raw)
    raw = re.sub(r"(?m)^-{5,}.*$|^\[(?:FR Doc|Federal Register).*$", " ", raw)
    raw = re.sub(r"(\w)-\n\s*(?=[a-z])", r"\1-", raw)
    raw = re.sub(r"\s+", " ", raw.replace("``", '"').replace("''", '"')).strip()
    raw = re.sub(r"^.{0,600}?\[ ?www\.gpo\.gov ?\]\s*", "", raw)  # issue, page and publisher line
    # The heading runs into the first sentence: give the addressee line and the text their own.
    raw = re.sub(r"\s+(?=Memorandum for the |By the authority vested in me)", ". ", raw)
    return raw.replace("[,]", ",").replace("[, and]", ", and").replace("[and]", "and")


def sentences(text: str) -> List[str]:
    masked = _ABBR.sub(lambda m: m.group(1).replace(".", "\0") + "\0", text)
    parts = re.split(r'(?<=[.;])["”)]?\s+(?=["“(A-Z\[])', masked)
    return [p.replace("\0", ".").strip() for p in parts if p.strip()]


def clip(value: Optional[str], limit: int) -> Optional[str]:
    value = (value or "").strip()
    if len(value) <= limit:
        return value or None
    return value[:limit].rsplit(" ", 1)[0].rstrip(",;: ") + "…"


def _alternatives(names: List[str]) -> str:
    return "|".join(sorted((re.escape(n) for n in names), key=len, reverse=True))


_NAMES: Dict[str, re.Pattern] = {}
for _d in DEPARTMENTS:
    names = _d["names"] + _d["sub_agencies"]
    # "Assistant Secretary of State" and "State Attorney General" are not the cabinet office.
    _NAMES[_d["id"]] = re.compile(rf"(?<!Assistant )(?<!Deputy )(?<!State )(?<!Under )\b(?:{_alternatives(names)})\b")

_US_STATE = re.compile(
    r"\b(?:Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|"
    r"Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|"
    r"Nebraska|Nevada|Hampshire|Jersey|Mexico|York|Carolina|Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Island|Tennessee|Texas|"
    r"Utah|Vermont|Virginia|Washington|Wisconsin|Wyoming)\s+$")  # "Texas Department of Transportation"

_ORDER = re.compile(r"\b(shall|must|is (?:hereby |further )?(?:directed|ordered|authorized|instructed)|are (?:hereby )?(?:directed|authorized))\b")
_CONSULT = re.compile(r"\b(?:in )?(?:consultation|consulting|coordination|coordinating|coordinate|consult)(?: with|,)[^.;]*$")
_ASIDE = re.compile(r",?\s+(?:in|after|and in) (?:consultation|coordination) with\b.*$")
# Closing boilerplate names OMB, or the department billed for printing, in nearly every order.
BOILERPLATE = re.compile(
    r"costs for publication|functions of the Director of the Office of Management and Budget|"
    r"otherwise affect|authority granted by law to an executive department|"
    r"authorized and directed to publish this|publish(?:ed)? (?:this \w+ )?in the Federal Register", re.I)

ROLE_RANK = {"directed": 0, "consulted": 1, "mentioned": 2}


def _role(sentence: str, start: int, end: int) -> str:
    if _CONSULT.search(sentence[:start]):
        return "consulted"
    if re.search(r"\bMemorandum for\b", sentence[:start]):  # the addressee
        return "directed"
    verb = _ORDER.search(sentence, end)
    # The verb must govern this office: no new clause in between, unless a list or a consultation aside.
    if verb:
        gap = _ASIDE.sub("", sentence[end:verb.start()])
        if len(gap) < 260 and not re.search(r"[;:]", gap):
            return "directed"
    if re.search(r"\b(?:requires?|directs?|authorizes?|prohibits?|allows?|orders?|instructs?)\s+(?:that\s+)?(?:the\s+)?$", sentence[:start]):
        return "directed"
    return "mentioned"


def affected_departments(text: str, *, excerpt: int = 420) -> List[dict]:
    """[{dept, role, evidence, count}] strongest role first; one row per department."""
    found: Dict[str, dict] = {}
    for sentence in sentences(text):
        if BOILERPLATE.search(sentence):
            continue
        for dept, pattern in _NAMES.items():
            for match in pattern.finditer(sentence):
                if _US_STATE.search(sentence[:match.start()]):
                    continue
                role = _role(sentence, match.start(), match.end())
                row = found.setdefault(dept, {"dept": dept, "role": role, "evidence": None, "count": 0})
                row["count"] += 1
                if row["evidence"] is None or ROLE_RANK[role] < ROLE_RANK[row["role"]]:
                    row["role"] = role
                    start = max(0, match.start() - excerpt // 2) if len(sentence) > excerpt else 0
                    if start:
                        start = sentence.find(" ", start) + 1
                    row["evidence"] = ("…" if start else "") + (clip(sentence[start:], excerpt) or "")
    return sorted(found.values(), key=lambda r: (ROLE_RANK[r["role"]], -r["count"], r["dept"]))


_MONEY = re.compile(r"\$\s?\d[\d,.]*(?:\s?(?:thousand|million|billion|trillion))?", re.I)
# "appropriate action" and "rescind the order" are not money.
_BUDGET = re.compile(r"\b(appropriations?|appropriated|budget (?:request|authority|proposal|resolution)|federal fund(?:s|ing)|"
                     r"(?:un)?obligated (?:funds|balances?|amounts)|obligat\w+ (?:of )?(?:any )?(?:federal )?funds|reprogram\w*|impound\w*|"
                     r"resci\w+ (?:of )?(?:unobligated|funds|funding|appropriat\w+)|grant fund(?:s|ing)|discretionary (?:grants|awards|funding))\b", re.I)
_BUDGET_NOISE = re.compile(r"subject to the availability of appropriations|relating to budgetary|"
                           r"appropriate (?:committees|congressional)|Committees? on Appropriations", re.I)


_FUNDS = re.compile(r"\b(pay|obligat\w*|make available|provides?|authorizes?|funds?|funding|funded|grants?|awards?|spend\w*|expenditures?|outlays?|loans?|contracts?|budget\w*|taxpayers?|"
                    r"invest\w*|financ\w+|costs?|subsid\w+|payments?)\b", re.I)
_TRADE_BALANCE = re.compile(r"trade (?:deficit|surplus|balance)|goods deficit", re.I)


def budget_clauses(text: str, limit: int = 4) -> List[dict]:
    """Sentences that move public money: a dollar amount with a funding word, or an appropriation / funding instruction."""
    out = []
    for sentence in sentences(text):
        if BOILERPLATE.search(sentence) or _BUDGET_NOISE.search(sentence):
            continue
        amounts = [re.sub(r"[.,]$", "", a.strip()) for a in _MONEY.findall(sentence)]
        if _BUDGET.search(sentence) or (amounts and _FUNDS.search(sentence) and not _TRADE_BALANCE.search(sentence)):
            out.append({"text": clip(sentence, 420), "amounts": amounts[:4],
                        "depts": [d for d, p in _NAMES.items() if p.search(sentence)]})
    out.sort(key=lambda c: not c["amounts"])
    return out[:limit]


REPORT_TYPES = [
    ("strategy", "전략·안보", r"\bstrategy\b|posture|national security|threat assessment|military|warfight|missile|cyber|counterterror|intelligence community|force structure"),
    ("fiscal", "재정·국채", r"refunding|borrowing|treasury bulletin|debt|budget|financial (?:report|statement|status)|\bTBAC\b|deficit|sources and uses|fiscal (?!years?\b)|appropriation|cost estimate|improper payment"),
    ("trade", "통상·대외", r"trade|tariff|foreign exchange|foreign investment|\bCFIUS\b|sanction|export control|exports?\b|imports?\b|customs|international|human rights|foreign"),
    ("statistics", "통계·지표", r"statistic|employment situation|consumer price|GDP|gross domestic|personal income|crop production|WASDE|supply and demand|survey|census|indicators?|quarterly|monthly|weekly|data book|yearbook"),
    ("economy", "경제·산업", r"economic|economy|market|industry|energy|outlook|supply chain|productivity|labor market|housing|agricultur|farm"),
]
_TYPES = [(k, re.compile(p, re.I)) for k, _, p in REPORT_TYPES]
TYPE_LABELS = {**{k: ko for k, ko, _ in REPORT_TYPES}, "oversight": "감찰·감사", "statutory": "의회 제출", "other": "기타 정책"}


def report_type(title: str, default: str = "other") -> str:
    for key, pattern in _TYPES:
        if pattern.search(title):
            return key
    return default


_TO_CONGRESS = re.compile(r"\breports?\b[^:]{0,80}\bto (?:the )?(?:U\.?S\.? )?Congress\b|\bCongressional Testimony\b", re.I)


def to_congress(row: dict) -> bool:
    """A report handed to Congress because a law asks for it. GAO's titles only tell a department to write one."""
    return row["origin"] in ("cmr", "record") or row["type"] == "statutory" or (row["origin"] != "gao" and bool(_TO_CONGRESS.search(row["title"])))


def department_of(agency: str) -> Optional[str]:
    """Which department an issuing agency's name belongs to; None when it is not a cabinet body."""
    value = (agency or "").lower().replace("&", "and").replace("u.s. ", "")
    reversed_name = re.match(r"\W*(.+?) department\b", value)  # GovInfo writes "Veterans Affairs Department"
    if reversed_name:
        name = reversed_name.group(1)
        value += f" | department of {name} | department of the {name}"
    best = None
    for dept in DEPARTMENTS:
        aliases = [dept["name_en"], *dept["names"], *dept["sub_agencies"], *dept.get("author_aliases", [])]
        for alias in aliases:
            alias = alias.lower().replace("&", "and").replace("u.s. ", "")
            if alias in value and (best is None or len(alias) > best[0]):
                best = (len(alias), dept["id"])
    return best[1] if best else None
