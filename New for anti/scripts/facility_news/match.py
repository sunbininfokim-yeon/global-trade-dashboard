"""Which facility a headline is about.

A name alone never decides it: "Hope", "Century" and "Newcastle" are mines, towns
and ordinary words at once. A headline is tied to a facility only when the name
stands in it together with something else that fits that facility: its country or
province, a company that owns or runs it, or a word for what it is. When the
same name belongs to facilities in several countries, only the country or the
company can settle it, and an unsettled headline is dropped, not guessed.
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Set, Tuple

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "public/data"

MINE = r"mines?|pits?|colliery|deposit|mining (?:complex|project|operations?)|open[- ]pit|operations?|project"
PLANT = r"smelter|refinery|processing plant|concentrator|plant|mill|works"
KIND_WORDS = {
    "metal_mine": MINE, "ore_mine": MINE, "coal_mine": MINE,
    "smelter": PLANT, "refinery": PLANT, "processing_plant": PLANT,
    "oil_refinery": r"refinery|refineries|refining complex|crude unit",
    "steel_plant": r"steel ?works|steel ?plant|steel ?mill|steel complex|blast furnaces?|mill|works|plant",
    "oil_gas_field": r"(?:oil|gas|gas condensate|offshore)?[ -]?fields?|oilfields?|gasfields?|platform|fpso|gas project|oil project|block",
    "power": r"(?:nuclear |coal |gas |thermal )?power (?:station|plant|complex)|nuclear (?:plant|station|site)|npp|reactors?|coal plant|gas plant|coal[- ]fired|units?",
    "port": r"ports?|(?:lng |oil |coal |export |ore |container )?terminals?|harbou?r",
}
KIND_KO = {
    "metal_mine": "광산", "ore_mine": "광산", "coal_mine": "광산|탄광", "smelter": "제련소", "refinery": "제련소", "processing_plant": "공장|제련소",
    "oil_refinery": "정유|정유공장|공장", "steel_plant": "제철소|제철|공장", "oil_gas_field": "유전|가스전", "power": "발전소|원전|화력|발전본부|\\d호기", "port": "항만|항|부두|터미널",
}
COMMODITY_WORDS = {
    "copper": "copper", "gold": "gold", "silver": "silver", "nickel": "nickel", "cobalt": "cobalt", "lithium": "lithium|spodumene", "zinc": "zinc", "lead": "zinc|lead-zinc",
    "tin": "tin", "iron_ore": "iron ore|iron-ore", "bauxite": "bauxite", "aluminum": "alumini?um|alumina", "manganese": "manganese", "chromium": "chrome|chromium|ferrochrome",
    "platinum": "platinum|palladium|pgm", "uranium_ore": "uranium", "rare_earths": "rare[- ]earths?", "graphite": "graphite", "coal": "coal", "oil": "oil|crude", "gas": "gas|lng", "steel": "steel",
}
# Taken off a facility's name to get at the part that identifies it.
GENERIC = {
    "mine", "mines", "mining", "coal", "gold", "copper", "nickel", "zinc", "iron", "ore", "lithium", "uranium", "bauxite", "silver", "lead", "tin", "platinum", "project", "complex", "operation", "operations",
    "refinery", "smelter", "steel", "plant", "works", "ironworks", "steelworks", "mill", "power", "station", "nuclear", "thermal", "cogeneration", "combined", "cycle", "ccgt", "chp", "oil", "gas", "condensate", "and", "the", "of",
    "field", "fields", "block", "area", "port", "terminal", "lng", "offshore", "onshore", "underground", "opencast", "surface", "open", "pit", "cut", "colliery", "processing", "aluminium", "aluminum", "alumina",
    "company", "co", "ltd", "corp", "inc", "group", "limited", "plc", "sa", "pt", "llc", "jsc", "unit", "phase", "expansion", "joint", "venture", "deposit", "quarry", "concentrator", "energy", "electric", "generating", "center", "centre",
}
# Ordinary words and people's names that are also facility names. They count only right next to the word for the facility.
COMMON = set("""
hope century premier royal victoria victory pioneer eagle falcon phoenix star sun moon silver golden diamond crown king queen prince mountain river lake valley ridge hill hills creek springs spring north south east west
northern southern eastern western central upper lower new old great grand big little black white red blue green yellow union liberty freedom independence republic national federal international global universal general
summit horizon frontier discovery enterprise alliance progress success triumph challenge apollo atlas titan hercules jupiter mars saturn venus neptune mercury orion alpha beta gamma delta omega sigma nova cascade
bonanza eldorado paradise eureka champion legacy heritage crescent cross cannon buffalo bear wolf lion tiger elephant kangaroo dragon thunder storm lightning rainbow sunrise sunset dawn aurora morning evening winter summer
rose lily jade pearl ruby emerald amber crystal granite marble stone rock sand clay salt sugar honey butter bell bridge gate tower castle church temple market street road park garden forest island beach bay cape point
cook smith johnson williams brown jones miller davis wilson martin thompson lewis scott mitchell campbell stewart murray gordon henry george william james john robert charles thomas joseph peter paul mark andrew david alexander
trinity santa maria san jose pedro juan luis antonio francisco carlos miguel rosario esperanza progreso porvenir buenavista bella vista santo domingo nueva sierra monte rio del las los el la
power first second third one two three four five six seven eight nine ten capital capitol future target trust trend trade deal strike cost price growth record demand supply output china india russia america
main long short high low deep wide open close trans gold corridor basin plateau ocean pacific atlantic arctic desert coast shore marine naval royal imperial colonial regal majestic noble
""".split())
COMPANY_DROP = re.compile(r"\b(?:pt|tbk|persero|ltd|limited|inc|corp(?:oration)?|co|company|plc|llc|jsc|pjsc|ojsc|oao|ao|sa|s\.a\.?|spa|s\.p\.a\.?|nv|bv|ag|gmbh|holdings?|group|pty|sab|cv|de|the|international|resources?|mining|minerals?|energy|coal|power|steel|gold|metals?|petroleum|oil|gas|generation|industries|investments?|development|operating|partners?|lp|asa|ab|oyj|kk|berhad|bhd)\b\.?", re.I)
# Company names that stand in front of the place in a refinery's or steelworks' name ("Saudi Aramco Ras Tanura").
BRANDS = """Saudi Aramco|Aramco|Sinopec|PetroChina|CNOOC|CNPC|ExxonMobil|Exxon Mobil|Esso|Shell|BP|Chevron|TotalEnergies|Total|Indian Oil|IOCL|IOC|BPCL|HPCL|MRPL|CPCL|Reliance|Nayara|Pertamina|Petrobras|Pemex|PDVSA|Ecopetrol|YPF|ENI|Eni|Repsol|Cepsa|Galp|Valero|Marathon|Phillips 66|HF Sinclair|PBF|Citgo|Motiva|Flint Hills|Delek|CVR|Suncor|Irving|Imperial|Rosneft|Lukoil|Gazprom Neft|Gazprom|Tatneft|Slavneft|Bashneft|Petronas|ENEOS|JXTG|Idemitsu|Cosmo|GS-Caltex|S-Oil|SK|Hyundai Oilbank|KNPC|ADNOC|NIOC|Sonatrach|Sasol|PKN Orlen|Orlen|MOL|OMV|Rompetrol|Hellenic|Motor Oil|Tupras|SOCAR|POSCO|Hyundai Steel|Dongkuk Steel|ArcelorMittal|Nippon Steel|JFE|Kobe Steel|Tata Steel|JSW|SAIL|Jindal|US Steel|U.S. Steel|Nucor|Cleveland-Cliffs|SSAB|Salzgitter|Thyssenkrupp|Voestalpine|Liberty|Metinvest|Severstal|MMK|NLMK|Evraz|Mechel|Ternium|Gerdau|CSN|Usiminas|Baowu|Baosteel|HBIS|Ansteel|Shougang|Shagang|Hoa Phat|Formosa""".split("|")
NOT_A_COMPANY = re.compile(r"government|ministry|state of|unknown|other|private|individual|public|natural persons?|n/a|small shareholders", re.I)
# Export controls and sanctions have a page of their own and stay there.
CONTROLS = re.compile(r"export (?:ban|curb|control|quota|restriction|halt|suspension|licen[cs]e|dut)|(?:bans?|halts?|suspends?|curbs?|restricts?) (?:\w+ ){0,3}exports?|sanction|entity list|blacklist|OFAC|embargo|수출 ?(?:통제|금지|제한|규제)|제재", re.I)


def fold(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c)).replace("’", "'").replace("–", "-")


@dataclass
class Target:
    id: str
    kind: str  # KIND_WORDS key
    iso: str
    name: str
    core: str
    commodities: List[str]
    companies: List[str]
    region: Optional[str] = None
    size: float = 0.0
    ko: List[str] = field(default_factory=list)
    alt: List[str] = field(default_factory=list)  # the place left when the company in front is taken off, and names given in config.json
    brand: Optional[str] = None


def core_of(name: str) -> str:
    name = re.sub(r"\([^)]*\)|\[[^\]]*\]", " ", fold(name)).split(" / ")[0]
    words = re.findall(r"[A-Za-z0-9'&.-]+", name)
    # "Port Talbot" is a town; the "Port" of "Port of Yeosu" is only the kind.
    town = {i for i, w in enumerate(words[:-1]) if w == "Port" and words[i + 1][0].isupper() and words[i + 1].lower() not in GENERIC}
    keep = [w for i, w in enumerate(words) if i in town or w.lower().strip(".") not in GENERIC and not re.fullmatch(r"[\dIVXivx.-]+|No\.?\d*", w)]
    return " ".join(keep).strip(" .-'&")


def companies_of(raw: Iterable[str], core: str) -> List[str]:
    out: Set[str] = set()
    inside = set(core.lower().split())
    for text in raw:
        for part in re.split(r"[;,/]| and ", fold(text or "")):
            part = re.sub(r"\[[^\]]*\]|\([^)]*\)|\d+(?:\.\d+)?%", " ", part)
            if NOT_A_COMPANY.search(part):
                continue
            short = " ".join(COMPANY_DROP.sub(" ", part).split()).strip(" .-&'")
            # A company named after the mine says nothing the mine's own name did not.
            if len(short) < 3 or short.lower() in COMMON or inside & set(short.lower().split()):
                continue
            out.add(short)
    return sorted(out)


def split_brand(core: str) -> Tuple[Optional[str], str]:
    """("Saudi Aramco", "Ras Tanura") from "Saudi Aramco Ras Tanura"."""
    for b in sorted(BRANDS, key=len, reverse=True):
        if core.lower().startswith(fold(b).lower() + " "):
            return b, core[len(b):].strip()
    return None, core


def _ok(core: str) -> bool:
    return len(core.replace(" ", "")) >= 4 and bool(re.search(r"[A-Za-z]{4}", core))


def load_targets(aliases: Dict[str, List[str]], names_en: Optional[Dict[str, List[str]]] = None) -> List[Target]:
    out = _load(aliases)
    for t in out:
        t.alt = list((names_en or {}).get(t.id, []))
        if t.kind in ("oil_refinery", "steel_plant", "power"):
            # The brand comes off the full name: core_of already made "Hyundai Dangjin" of "Hyundai Steel Dangjin".
            t.brand, rest = split_brand(re.sub(r"^(?:PT|JSC|PJSC|OAO)\s+", "", fold(t.name)))
            rest = core_of(rest)
            if t.brand and _ok(rest) and rest.lower() != t.core.lower():
                t.alt.append(rest)
        if t.kind in ("oil_refinery", "steel_plant"):
            # A company nobody listed: the place is what stands last ("Ukrtatnafta Kremenchuk").
            words = t.core.split()
            for n in (1, 2):
                tail = " ".join(words[-n:])
                if len(words) > n and len(tail) >= 5 and _ok(tail) and words[-n - 1] != "Port":
                    t.alt.append(tail)
                    t.brand = t.brand or " ".join(words[:-n])
        if t.kind == "oil_gas_field":
            words = t.core.split()  # "Tengiz FGP", "Tengiz SGI-SGP": stages of one field
            while len(words) > 1 and re.fullmatch(r"[A-Z]{2,4}(?:-[A-Z]{2,4})?", words[-1]):
                words.pop()
            if len(words) < len(t.core.split()) and _ok(" ".join(words)):
                t.alt.append(" ".join(words))
    return out


def _load(aliases: Dict[str, List[str]]) -> List[Target]:
    out: List[Target] = []
    path = DATA / "facility_owners_v1.json"
    found = json.loads(path.read_text(encoding="utf-8"))["facilities"] if path.exists() else {}
    for path in sorted((DATA / "mine_facts").glob("???.json")):
        for i, r in json.loads(path.read_text(encoding="utf-8"))["facilities"].items():
            if r.get("owners") and i not in found:
                found[i] = r
    for path in sorted((DATA / "resource_monitor/countries").glob("*.json")):
        # The US and China keep owners in facility_details; their list rows are only stubs.
        whole = {k: v for part in (DATA / "resource_monitor/facility_details" / path.stem).glob("*.json") for k, v in json.loads(part.read_text(encoding="utf-8")).items()}
        for f in json.loads(path.read_text(encoding="utf-8")):
            f = {**f, **whole.get(f["id"], {})}
            core = core_of(f["name"])
            if not _ok(core) and f["id"] not in aliases:
                continue
            made = [m["value"] for m in f.get("metrics") or [] if m.get("kind") in ("production", "capacity") and isinstance(m.get("value"), (int, float))]
            names = [f.get("operator") or ""] + [o["name"] for o in f.get("owners") or []] + [name for name, _ in (found.get(f["id"]) or {}).get("owners", [])]
            out.append(Target(f["id"], f["facility_type"], f["country_iso3"], f["name"], core, f["commodities"], companies_of(names, core), size=max(made, default=0), ko=aliases.get(f["id"], [])))
    for path in sorted((DATA / "power_plants/countries").glob("*.json")):
        for p in json.loads(path.read_text(encoding="utf-8")):
            core = core_of(p["name"])
            if not _ok(core) and p["id"] not in aliases:
                continue
            mw = sum(u.get("mw") or 0 for u in p["units"] if u.get("status") in ("operating", "construction"))
            goods = sorted({{"coal": "coal", "gas": "gas", "oil": "oil", "nuclear": "uranium_ore"}.get(u.get("category"), "") for u in p["units"]} - {""})
            out.append(Target(p["id"], "power", path.stem, p["name"], core, goods, companies_of([p.get("owner") or "", p.get("parent") or ""], core), region=p.get("region"), size=mw, ko=aliases.get(p["id"], [])))
    for c in json.loads((DATA / "resource_ports_v1.json").read_text(encoding="utf-8"))["countries"]:
        for p in c["ports"]:
            core = core_of(p["name"])
            if not _ok(core) and p["portid"] not in aliases:
                continue
            tonnes = sum((v.get("export_t") or 0) + (v.get("import_t") or 0) for v in p["year"].values())
            out.append(Target(p["portid"], "port", c["iso3"], p["name"], core, [], [], size=tonnes, ko=aliases.get(p["portid"], [])))
    return out


NATIONS = re.compile(r"(?:indian|african|american|canadian|australian|russian|chinese|ukrainian|iranian|iraqi|saudi|brazilian|mexican|chilean|peruvian|indonesian|korean|japanese|turkish|egyptian|nigerian|asian|european|carolina|dakota|virginia|zealand|guinea|lanka|africa|arabia|korea|sudan|wales|january|february|march|april|may|june|july|august|september|october|november|december|alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|hawaii|idaho|illinois|indiana|iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|ohio|oklahoma|oregon|pennsylvania|tennessee|texas|utah|vermont|washington|wisconsin|wyoming|alberta|ontario|quebec|manitoba|saskatchewan|queensland|tasmania|victoria)")
# Companies whose name holds a country's.
NAMED_AFTER = re.compile(r"Anglo[- ]American|American (?:Eagle|Electric Power|Water)|Indian Oil|South32|US Steel|U\.S\. Steel|Nippon Steel|China Molybdenum|Vedanta Zambia", re.I)
# "South Carolina" is not "Carolina", "New Hope" is not "Hope".
LONGER = re.compile(r"\b(?:South|North|East|West|New|Mount|Mt\.?|Port|Fort|Lake|San|Santa|Santo|Los|Las|El|La|Saint|St\.?|Upper|Lower|Greater|Great|Old|Big)[ -]$")


WEAK = "후보"


class Matcher:
    def __init__(self, targets: Sequence[Target], countries: Dict[str, List[str]], places: Set[str], nations: Set[str]):
        self.by_core: Dict[str, List[Target]] = defaultdict(list)
        # A site named after its country ("Coal Zimbabwe Mine") matches every story from there.
        for t in targets:
            for name in dict.fromkeys([t.core, *t.alt]):
                low = name.lower()
                if low and low not in nations and not NATIONS.fullmatch(low):
                    self.by_core[low].append(t)
        self.first: Dict[str, List[str]] = defaultdict(list)  # first word -> cores, longest first
        for core in self.by_core:
            self.first[core.split()[0]].append(core)
        for v in self.first.values():
            v.sort(key=len, reverse=True)
        self.places = places  # countries, provinces and big cities: a name that is also a place
        self.countries = {iso: re.compile(r"(?<![\w-])(?:" + "|".join(re.escape(fold(a)) for a in sorted(names, key=len, reverse=True)) + r")(?![\w])", re.I) for iso, names in countries.items() if names}
        self.ko = [(phrase, t) for t in targets for phrase in t.ko]

    def countries_in(self, text: str) -> Set[str]:
        text = NAMED_AFTER.sub(" ", text)
        return {iso for iso, rx in self.countries.items() if rx.search(text)}

    def match(self, title: str, *, stated: Sequence[str] = ()) -> List[Tuple[Target, str]]:
        """[(facility, why)]. `stated`: countries the source itself gives for the item."""
        if CONTROLS.search(title):
            return []
        text = fold(title)
        low = text.lower()
        words = re.findall(r"[a-z0-9'&.-]+", low)
        found: Dict[str, Tuple[Target, str]] = {t.id: (t, "이름·시설 종류") for phrase, t in self.ko if phrase in title}
        here = self.countries_in(text) | set(stated)
        taken: List[Tuple[int, int]] = []
        cores = {c for w in words for c in self.first.get(w.strip(".-'"), ())} | {c for w in words if w.endswith("'s") for c in self.first.get(w[:-2], ())}
        for core in sorted(cores, key=len, reverse=True):
            m = re.search(rf"(?<![\w-]){re.escape(core)}(?!\w)", low)
            # Written as a name: a lower-case word in running text is not one.
            if not m or not text[m.start()].isupper() or LONGER.search(text[:m.start()]) or any(a <= m.start() and m.end() <= b and (b - a) > len(core) for a, b in taken):
                continue
            hits = self._settle(core, self.by_core[core], low, m, here)
            if hits:
                taken.append(m.span())
                for t, why in hits:
                    found[t.id] = (t, why)
        return list(found.values())

    def _settle(self, core: str, group: List[Target], low: str, m: re.Match, here: Set[str]) -> List[Tuple[Target, str]]:
        """Facilities this name may mean. WEAK ones are only candidates: kept when a reader confirms them."""
        plain = core in COMMON or core in self.places or all(w in COMMON for w in core.split()) or len(core) < 5
        rest = low[:m.start()] + " | " + low[m.end():]
        out = []
        near = set()
        for t in group:
            kind = KIND_WORDS[t.kind]
            beside = bool(re.match(rf"(?:'s)?(?:[ -](?!in\b|at\b|to\b|and\b|as\b|with\b|for\b)[\w-]+){{0,3}}[ -](?:{kind})\b", low[m.end():])
                          or re.search(rf"\b(?:{kind})(?: at| in| of| near)?(?: the)? $", low[:m.start()]))
            beside = beside or t.kind == "port" and core.startswith("port ")
            typed = beside or bool(re.search(rf"\b(?:{kind})\b", rest))
            goods = "|".join(COMMODITY_WORDS[c] for c in t.commodities if c in COMMODITY_WORDS)
            traded = bool(goods and re.search(rf"\b(?:{goods})\b", rest))
            company = next((c for c in t.companies + ([t.brand] if t.brand else []) if re.search(rf"(?<!\w){re.escape(fold(c).lower())}(?!\w)", rest)), None)
            country = t.iso in here
            if t.kind == "port" and not beside:
                continue  # a port shares its name with the city
            if here and not country and not company and (plain or not (typed or traded)):
                continue  # set in another country
            if plain and not beside and not company:
                continue
            if not (typed or traded or company or country):
                if plain or len(core) < 7:
                    continue
            if company and (typed or traded or country) and not (plain and not (beside or country)):
                why = "이름·회사"
            elif country and (beside or (typed or traded) and not plain):
                why = "이름·나라"
            else:
                why = WEAK
            if beside:
                near.add(t.id)
            out.append((t, why))
        if near:  # "Rumaila oil field" is not the Rumaila power station
            out = [x for x in out if x[0].id in near or x[1] == "이름·회사"]
        if not out:
            return []
        strong = [x for x in out if x[1] != WEAK]
        by_company = [x for x in out if x[1] == "이름·회사"]
        if by_company:
            out = by_company
        elif strong:
            out = strong
        # Several sites answer to the name: nothing here says which.
        if len({(t.iso, t.kind, t.core) for t, _ in out}) > 1:
            out = [(t, WEAK) for t, _ in out]
        same = len({(t.iso, t.core) for t, _ in out}) == 1  # phases and blocks of one site
        return sorted(out, key=lambda x: -x[0].size)[:16 if same else 6]
