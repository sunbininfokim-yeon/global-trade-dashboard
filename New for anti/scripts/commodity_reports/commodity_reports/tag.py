"""Decide which (commodity, country) window a report belongs on.

The rule the dashboard needs is not "who published it" but "what is it
about": a USDA release on Brazilian wheat belongs on Brazil·밀, not on
USA·밀. So the text decides the country, and the publisher's own country is
only a fallback for releases that name no country at all (CONAB's
"Acompanhamento da safra" never says "Brazil" -- it does not have to).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# Words that make a bare metal or crop noun a market statement rather than a
# figure of speech ("lead the talks", "golden opportunity", "corn maze").
CONTEXT_TERMS = [
    # Coal mines and coal ports: compounds, so no other commodity is affected.
    "coal mine", "coal mines", "coal handling", "coal transshipment", "coal transhipment",
    "перевалка угля", "перевалку угля", "перевалки угля",
    "перевозка угля", "перевозку угля", "перевозки угля", "перевозок угля", "экспорта угля",
    "ржд", "coal rail", "rail tariff", "rail freight", "railway tariff", "railways",
    "production", "producer", "output", "harvest", "crop", "yield", "acreage",
    "planting", "planted", "sown", "supply", "demand", "stocks", "inventory",
    "inventories", "export", "exports", "import", "imports", "shipment",
    "shipments", "price", "prices", "market", "tonne", "tonnes", "ton", "tons",
    "bushel", "bushels", "barrel", "barrels", "metric", "mine", "mining",
    "smelter", "refinery", "refined", "concentrate", "reserves", "forecast",
    "estimate", "estimates", "outlook", "balance sheet", "consumption",
    "statistics", "statistical", "surplus", "deficit", "tariff", "tariffs",
    "traded", "trading", "commodity exchange", "futures", "offtake", "smelting",
    "estadística", "estadísticas", "mercado", "pasar",
    # Portuguese (CONAB): public-stock purchases and auctions are market news.
    "estoques", "estoque", "toneladas", "leilão", "leilões", "leilao", "leiloes",
    "oferta", "demanda", "exportações", "exportacoes", "importações", "preços", "precos",
    # Policy moves a market as much as a harvest does.
    "regulation", "regulations", "regulatory", "rulebook", "policy", "sanctions", "ban",
    "critical mineral", "critical minerals", "strategic reserve",
    "levy", "export ban", "export duty", "export tax", "quota", "quotas",
    "pungutan", "bea keluar", "harga referensi", "RKAB", "kuota", "dipangkas",
    "생산", "수확", "수출", "수입", "재고", "가격", "전망", "출하",
    "produção", "producao", "safra", "colheita", "exportação", "exportacao",
    "estimada", "estimativa", "produccion", "producción",
    "cosecha", "exportaciones", "exportación", "precio", "precios", "preço", "mercado",
    "добыч", "урожа", "экспорт",
    # Producer-country languages of the rubber and palm-oil windows, whose
    # boards publish in them (ANRPC members, MPOB, GAPKI, RAOT, VRA).
    "ekspor", "impor", "eksport", "produksi", "pengeluaran", "harga", "stok",
    "ส่งออก", "ราคา", "ผลผลิต", "xuất khẩu", "sản lượng", "giá cả",
    "出口", "进口", "产量", "价格", "库存",
]


# "Indonesia orders safety checks at all mines" names no commodity and concerns every one.
MINE_WIDE = re.compile(
    r"\bmine safety\b|\b(?:all|every|nationwide|illegal|[0-9][0-9,.]*)\s+(?:\w+\s+)?mines\b|\bmines (?:nationwide|across)\b|\bmine sites\b"
    r"|\bmining (?:permits?|licen[cs]es?|concessions?|sector|operations|companies|safety|activit(?:y|ies))\b"
    r"|\bkeselamatan (?:tambang|pertambangan)\b|\binspeksi tambang\b|\b(?:seluruh|semua) tambang\b|\bizin (?:usaha )?(?:tambang|pertambangan)\b|\bizin usaha pertambangan\b"
    r"|非煤矿山|矿山安全|全国矿山", re.I)
MINE_STEP = re.compile(
    r"\b(?:safety|inspect|audit|crackdown|suspen|halt|revok|cancel|moratorium|shut)\w*|\b(?:keselamatan|inspeksi|pengawasan|penertiban|dicabut|cabut|dihentikan|dibekukan)\b"
    r"|检查|整治|停产|监察", re.I)
NOT_MINES = re.compile(r"\b(?:bitcoin|crypto\w*|data mining|land ?mines?|naval|sea mines?|minesweep\w*|minefield|Hormuz)\b", re.I)
# What set the step off is not what it covers: "... after China coal mine disaster".
CAUSE = re.compile(r"\b(?:after|following|in (?:the )?wake of|amid|usai|setelah|pasca|menyusul)\b", re.I)


def mine_wide_head(title: str) -> str:
    """The part of the headline that states a mining-wide step, or ''."""
    head = CAUSE.split(title or "", maxsplit=1)[0].strip()
    return head if MINE_WIDE.search(head) and MINE_STEP.search(head) and not NOT_MINES.search(title) else ""


# Indonesia's yearly output approvals. A headline that names no ore is about the two that dominate them.
RKAB = re.compile(r"\bRKAB\b")
RKAB_GOODS = ["nickel", "thermal_coal"]
# A charge on Indonesian miners at large (PMK 95/2026, a 60% state take): the ores its reports name.
IDN_LEVY = re.compile(r"(?=.*\bIndonesian?\b)(?=.*\b(?:miners?|mining|mines)\b)(?=.*\b(?:lev(?:y|ies)|royalt(?:y|ies)|windfall|state (?:take|revenue))\b)|\bPMK 95\b", re.I)
IDN_LEVY_GOODS = ["nickel", "thermal_coal", "copper", "tin"]


def unnamed_goods(title: str, publisher_url: Optional[str], outlets: Dict[str, List[str]]) -> List[str]:
    """Commodities for a headline that names none: the outlet's own market, else what the Indonesian rule covers."""
    from .newsfilter import registrable_domain
    own = outlets.get(registrable_domain(publisher_url or ""))
    title = title or ""
    return list(own or (RKAB_GOODS if RKAB.search(title) else IDN_LEVY_GOODS if IDN_LEVY.search(title) else []))


def compile_terms(terms: Sequence[str]) -> List[re.Pattern[str]]:
    r"""Word-boundary match for ASCII terms, substring for everything else.

    CJK and Korean have no spaces to anchor on, so `\b` never fires there;
    Latin terms need it or "tin" matches "tinned" and "corn" matches
    "Cornwall".
    """
    out: List[re.Pattern[str]] = []
    for term in terms:
        term = term.strip()
        if not term:
            continue
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9 .'\-/]*", term):
            out.append(re.compile(rf"(?<![A-Za-z0-9]){re.escape(term)}(?![A-Za-z0-9])", re.I))
        else:
            # IGNORECASE matters beyond Latin script: "Việt Nam", "Thái Lan"
            # and "Нефть" are capitalized in headlines, the aliases are not.
            # CJK and Hangul have no case, so it changes nothing there.
            out.append(re.compile(re.escape(term), re.I))
    return out


def _compile_cased(terms: Sequence[str]) -> List[re.Pattern[str]]:
    """Case-sensitive aliases -- `US` is a country, `us` is a pronoun."""
    return [
        re.compile(rf"(?<![A-Za-z0-9]){re.escape(t)}(?![A-Za-z0-9])")
        for t in terms
        if t.strip()
    ]


@dataclass
class CommodityTagger:
    """Dashboard commodity keys (`soybeans`, `iron_ore`…) found in free text."""

    patterns: Dict[str, List[re.Pattern[str]]]
    requires_context: Dict[str, bool]
    labels_ko: Dict[str, str]
    context_pats: List[re.Pattern[str]]
    # Aliases that count only next to a market term, on a commodity whose
    # other aliases are unambiguous ("cao su" is always rubber, "rubber" is
    # also a stamp).
    context_patterns: Dict[str, List[re.Pattern[str]]] = field(default_factory=dict)
    # Phrases that contain an alias but name another market: "crude steel"
    # and "crude palm oil" are not crude oil.
    not_when: Dict[str, List[re.Pattern[str]]] = field(default_factory=dict)
    # Windows that share one alias list (uranium / uranium_ore: two menus on
    # the same market news) -> the first such key. They count as one slot
    # against max_commodities, so a cap can never keep one and drop its twin.
    slots: Dict[str, str] = field(default_factory=dict)

    @classmethod
    def from_config(cls, cfg: Dict[str, Any]) -> "CommodityTagger":
        pats, need, labels, ctx, excl, slots = {}, {}, {}, {}, {}, {}
        first_by_aliases: Dict[Tuple[str, ...], str] = {}
        for key, meta in (cfg.get("commodities") or {}).items():
            alias_key = tuple(sorted(a.strip().lower() for a in meta.get("aliases") or [] if a.strip()))
            slots[key] = first_by_aliases.setdefault(alias_key, key) if alias_key else key
            pats[key] = compile_terms(meta.get("aliases") or [])
            need[key] = bool(meta.get("require_context"))
            labels[key] = meta.get("label_ko") or key
            ctx[key] = compile_terms(meta.get("context_aliases") or [])
            # Longest first: "crude palm oil" must go before "palm oil" or
            # "crude palm", or the leftover "crude"/"oil exports" still matches.
            excl[key] = compile_terms(sorted(meta.get("not_when") or [], key=len, reverse=True))
        return cls(pats, need, labels, compile_terms(CONTEXT_TERMS), ctx, excl, slots)

    def cap(self, commodities: Sequence[str], limit: int) -> List[str]:
        """The first `limit` windows, twins (same alias list) counted once."""
        kept: List[str] = []
        used: List[str] = []
        for key in commodities:
            slot = self.slots.get(key, key)
            if slot not in used:
                if len(used) >= limit:
                    continue
                used.append(slot)
            kept.append(key)
        return kept

    def has_context(self, text: str) -> bool:
        return any(p.search(text) for p in self.context_pats)

    def tag(self, text: str) -> List[str]:
        has_context = self.has_context(text)
        hits = []
        for key, pats in self.patterns.items():
            own = text
            for p in self.not_when.get(key, []):
                own = p.sub(" ", own)
            plain = any(p.search(own) for p in pats)
            if plain and self.requires_context[key] and not has_context:
                plain = False
            contextual = has_context and any(p.search(own) for p in self.context_patterns.get(key, []))
            if plain or contextual:
                hits.append(key)
        return hits


# "Centre to audit all mines": the Indian press's word for the union government.
# Only as the opening subject; "Research Centre to open" is a building.
_LEADING_GOVERNMENT = [("IND", re.compile(
    r"^Centre (?i:to|orders?|asks?|announces?|plans?|approves?|directs?|seeks?|tells?|launches|bans?|proposes?)\b"))]


@dataclass
class CountryTagger:
    """ISO3 codes for the countries a report actually talks about."""

    # (iso3, compiled pattern, alias length) -- length breaks ties so that
    # "Papua New Guinea" wins over "Guinea" and "North Korea" over "Korea".
    entries: List[Tuple[str, re.Pattern[str], int]]
    names: Dict[str, str]
    names_ko: Dict[str, str]

    @classmethod
    def from_config(cls, cfg: Dict[str, Any]) -> "CountryTagger":
        entries: List[Tuple[str, re.Pattern[str], int]] = []
        names, names_ko = {}, {}
        for iso, meta in (cfg.get("countries") or {}).items():
            names[iso] = meta.get("name") or iso
            names_ko[iso] = meta.get("name_ko") or meta.get("name") or iso
            aliases = list(meta.get("aliases") or []) + list(meta.get("regions") or [])
            for pat, alias in zip(compile_terms(aliases), aliases):
                entries.append((iso, pat, len(alias)))
            cased = list(meta.get("cased_aliases") or [])
            for pat, alias in zip(_compile_cased(cased), cased):
                entries.append((iso, pat, len(alias)))
        # Longest alias first, so the winner claims the span before a shorter
        # alias of a different country can.
        entries.sort(key=lambda e: -e[2])
        return cls(entries, names, names_ko)

    def tag(self, text: str) -> List[str]:
        claimed: List[Tuple[int, int]] = []
        found: List[str] = []

        def overlaps(a: int, b: int) -> bool:
            return any(a < end and start < b for start, end in claimed)

        for iso, pat, _ in self.entries:
            for m in pat.finditer(text):
                if overlaps(m.start(), m.end()):
                    continue
                claimed.append((m.start(), m.end()))
                if iso not in found:
                    found.append(iso)
        if not found:
            found = [iso for iso, pat in _LEADING_GOVERNMENT if pat.search(text)]
        return found


@dataclass
class Tagged:
    commodities: List[str]
    countries: List[str]
    scope: str  # "country" when a country is named, else "global"
    country_source: str  # "text" | "source_default" | "none"


# Unit names and set phrases that embed a country adjective but never mean
# the country. Found via a real miscount: an EIA gas report quoting a price
# in "million British thermal units (MMBtu)" landed on the UK's window over
# a purely domestic US release. Extend this list as more turn up rather than
# trying to enumerate every possible collocation up front.
_FALSE_COUNTRY_COLLOCATIONS = [
    re.compile(r"british\s+thermal\s+units?", re.I),
    # New Mexico and New England are not stripped here: they are USA regions
    # in countries.json, and the longer alias claims the span before
    # "mexico"/"england" can. Stripping them lost the US as well, so a world
    # publisher's "New Mexico uranium mine" story fell to _global (2026-10-16).
    #
    # A sea and an island, not Guinea the country -- both landed on GIN, now
    # a bauxite window that matters (2026-10-16). "Papua New Guinea" is a
    # country alias of its own and must survive, hence the lookbehind.
    # The miner, not the country (2026-12-24: its Chilean mine was filed under USA).
    re.compile(r"anglo[\s-]american", re.I),
    re.compile(r"bay\s+of\s+bengal", re.I),
    re.compile(r"gulf\s+of\s+guinea", re.I),
    re.compile(r"(?<!papua\s)new\s+guinea", re.I),
    # The dollar sign, not the country: "US$50 billion" matched the cased
    # alias "US" (8 reports on 2026-10-21, from Cochilco to a nickel export
    # target). Case-sensitive on purpose -- "us$" is not a word anyone writes.
    re.compile(r"\bUS\s?\$"),
]


def _strip_false_country_collocations(text: str) -> str:
    for pat in _FALSE_COUNTRY_COLLOCATIONS:
        text = pat.sub("", text)
    return text


def tag_report(
    *,
    title: str,
    summary: str,
    commodity_tagger: CommodityTagger,
    country_tagger: CountryTagger,
    commodity_hint: Iterable[str] = (),
    default_country: Optional[str] = None,
    max_countries: int = 3,
    max_commodities: int = 3,
    commodity_text: str = "text",
) -> Tagged:
    """Tag one report.

    The title carries the claim; the summary only corroborates it. Both are
    read for commodities (a WASDE headline names none of the crops it
    revises), but a country found only in the body is kept behind the ones in
    the headline -- "Argentina's drought lifts US soybean exports" is a US
    report that mentions Argentina, and the ordering is what says so.
    """
    title = title or ""
    summary = summary or ""
    both = f"{title}\n{summary}"

    # "title": the headline alone names the commodities (EU DG AGRI's egg
    # supply-chain story mentions soy feed in its body; it is not a soybean
    # report). Countries still come from both.
    commodities = commodity_tagger.tag(title if commodity_text == "title" else both)
    # A source's prior (ANRPC is about rubber, ITA about tin) applies only to
    # a market story. Without that, every speech, workshop and membership
    # notice a commodity body posts filed as a report on the commodity -- a
    # secretary general's forum keynote was sitting on the rubber board.
    # Named reports that carry no market word ("Monthly NR Statistical
    # Report") still land through the series catalog (build.py).
    if not commodities and commodity_tagger.has_context(both):
        commodities = [c for c in commodity_hint if c in commodity_tagger.patterns]

    in_title = country_tagger.tag(_strip_false_country_collocations(title))
    in_body = [c for c in country_tagger.tag(_strip_false_country_collocations(summary)) if c not in in_title]
    countries = (in_title + in_body)[:max_countries]

    if countries:
        scope, origin = "country", "text"
    elif default_country:
        countries, scope, origin = [default_country], "country", "source_default"
    else:
        scope, origin = "global", "none"

    return Tagged(
        commodities=commodity_tagger.cap(commodities, max_commodities),
        countries=countries,
        scope=scope,
        country_source=origin,
    )
