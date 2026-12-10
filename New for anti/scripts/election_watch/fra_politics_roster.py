"""Convert France's reviewed personnel file and official live lists into office terms."""

import json
import re
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile
from urllib.parse import urljoin

from election_watch.extract_usa_congress_officers import text_of
from politics_office_terms import reconcile_terms
from usa_politics_people import name_key, words

ELYSEE = "https://www.elysee.fr/la-presidence/cabinet-du-president-de-la-republique-et-services-de-l-elysee"
GOVERNMENT = "https://www.info.gouv.fr/composition-du-gouvernement"
SENATE_GROUPS = "https://www.senat.fr/senateurs/grp.html"
ASSEMBLY_CATALOG = "https://data.assemblee-nationale.fr/acteurs/deputes-en-exercice"
ASSEMBLY_PATH = (r"/static/openData/repository/\d+/amo/deputes_actifs_mandats_actifs_organes/"
                 r"AMO10_deputes_actifs_mandats_actifs_organes\.json\.zip")
ASSEMBLY_CURRENT = "/static/openData/repository/17/amo/deputes_actifs_mandats_actifs_organes/AMO10_deputes_actifs_mandats_actifs_organes.json.zip"
ELYSEE_TITLES = {
    "secretaire general": "사무총장",
    "chef de l etat major particulier": "대통령 특별군사참모장(실장급)",
    "directeur de cabinet": "대통령 비서실장",
    "conseiller diplomatique sherpa g20 sherpa g7": "외교 수석고문·G7/G20 셰르파",
    "secretaire general adjoint": "사무차장",
    "conseiller special": "특별고문(수석급)",
    "directeur adjoint de cabinet": "비서실 부실장·대통령실 행정총괄",
    "chef de cabinet": "일정·운영 담당 실장·지방고문",
    "cheffe de cabinet adjointe": "일정·운영 담당 부실장",
    "chef de cabinet adjoint": "일정·운영 담당 부실장",
}
PORTFOLIOS = {
    "finance": ("경제·재정", r"economie|finances"),
    "foreign": ("유럽·외교", r"affaires etrangeres|europe et des affaires"),
    "defence": ("군·보훈장관", r"armees|defense"),
    "interior": ("내무장관", r"interieur"),
}
CORE_TITLES = {
    "president": r"president(?:e)? de la republique francaise|president(?:e)? francais(?:e)?",
    "prime_minister": r"premi(?:er|ere) ministre francais(?:e)?",
    "assembly_speaker": r"president(?:e)? de l assemblee nationale",
    "senate_speaker": r"president(?:e)? du senat francais",
}
HONORIFIC = re.compile(r"^(?:M\.?|Mme\.?|Madame|Monsieur|Général d.armée)\s+", re.I)


def slug(value):
    return "-".join(words(value).split())


def seat(office_id, row, group, institutions, url=None, *, title_pattern=None):
    return {
        "office_id": office_id, "person_id": name_key(row["name"]), "name": row["name"],
        "label": row.get("name_ko") or row["name"], "role": row.get("role") or office_id,
        "group": group, "institutions": institutions, "source_url": row.get("source_url") or url,
        "since": row.get("since") or row.get("appointed"), "title_pattern": title_pattern,
    }


def minister_scope(role):
    return next((key for key, (korean, french) in PORTFOLIOS.items()
                 if role.startswith(korean) or re.search(rf"\b(?:{french})\b", words(role))), None)


def minister_id(role, delegate=False):
    numbered = minister_scope(role) if not delegate else None
    return f"minister:{numbered or slug(role) or role}"


def elysee_id(role):
    if role.startswith("사무차장"):
        role = "사무차장"
    return f"elysee:{role}"


def group_title(name, abbreviation=None):
    names = [re.escape(words(name))]
    if abbreviation and len(words(abbreviation)) >= 2:
        names.append(re.escape(words(abbreviation)))
    return r"(?:president(?:e)?|chef(?:fe)?) (?:du |de la |de l )groupe (?:" + "|".join(names) + ")"


def reviewed_offices(data):
    result = {}
    def add(source, offices, url):
        result[source] = {"status": "reference", "checked_at": data["as_of"], "source_url": url,
                          "complete": True, "offices": offices}

    for key, section, group, office in (
        ("president", "elysee", "presidency", "대통령"), ("prime_minister", "matignon", "premiership", "총리"),
    ):
        row = {**data[key], "role": office}
        add(key, [seat(key, row, group, [section], title_pattern=CORE_TITLES[key])], row["source_url"])

    for key, group, institution in (
        ("elysee", "elysee_staff", "elysee"), ("prime_ministers_office", "matignon_staff", "matignon"),
    ):
        section = data[key]
        rows = [row for items in section.values() if isinstance(items, list) for row in items if "name" in row]
        add(key, [seat(elysee_id(row["role"]) if key == "elysee" else f"matignon:{row['role']}",
                       row, group, [institution], section["source_url"]) for row in rows], section["source_url"])

    section = data["government"]
    ministers = []
    for field, delegate in (("ministers", False), ("위임장관", True)):
        for row in section[field]:
            scope = minister_scope(row["role"]) if not delegate else None
            ministers.append(seat(minister_id(row["role"], delegate), row, "ministers",
                                  ["government", *([scope] if scope else [])], section["source_url"],
                                  title_pattern=minister_title(scope)))
    add("government", ministers, section["source_url"])

    for key, group in (("national_assembly", "assembly"), ("senate", "senate")):
        section = data[key]
        speaker_key = f"{group}_speaker"
        offices = [seat(speaker_key, section["speaker"], group, [group, "parliament"],
                        section["source_url"], title_pattern=CORE_TITLES[speaker_key])]
        for row in section["groups"]:
            name = row.get("leader") or row.get("president")
            if name:
                title = f"{row['name']} 원내대표"
                offices.append(seat(f"{group}:{slug(row['name'])}", {
                    "name": name, "role": title, "since": row.get("president_since"),
                }, group, [group, "parliament"], row.get("source_url") or section["source_url"],
                    title_pattern=group_title(row["name"])))
        add(group, offices, section["source_url"])

    parties = []
    for key, row in data["orientation"].items():
        if not isinstance(row, dict) or "people" not in row:
            continue
        code = re.search(r"\(([A-Za-z]+)\)", key)
        party = f"party_{code[1].lower() if code else slug(row['party'])}"
        for person in row["people"]:
            parties.append(seat(f"{party}:{person['role']}", {
                **person, "role": f"{row['party']} · {person['role']}",
            }, "parties", ["party_leadership", party], row.get("source_url")))
    add("parties", parties, data["orientation"]["source_url"])
    return result


def minister_title(scope):
    return {
        "finance": r"ministre(?: de l economie| des finances)(?: francais(?:e)?)?",
        "foreign": r"ministre francais(?:e)? des affaires etrangeres|ministre de l europe et des affaires etrangeres",
        "defence": r"ministre francais(?:e)? (?:des armees|de la defense)|ministre des armees",
        "interior": r"ministre francais(?:e)? de l interieur",
    }.get(scope)


def parse_elysee(raw, reference):
    html = raw.decode("utf-8", errors="replace")
    block = re.search(r'<h2\b[^>]*id="cabinet-du-pr[^"]*"[^>]*>.*?</h2>(.*?)<h[23]\b', html, re.I | re.S)
    if not block:
        raise ValueError("Élysée cabinet section missing")
    prior = {(row["office_id"], row["person_id"]): row for row in reference}
    offices = []
    for match in re.finditer(r"(?:<p\b[^>]*>|<br\s*/?>)\s*([^:<]+):\s*(?:&nbsp;\s*)*<strong>(.*?)</strong>", block[1], re.I | re.S):
        title, name = map(text_of, match.groups())
        role = ELYSEE_TITLES.get(words(title))
        if not role and words(title).startswith(("directeur", "directrice", "conseiller special", "conseillere speciale",
                                                  "secretaire general", "chef de cabinet", "cheffe de cabinet")):
            role = title
        name = HONORIFIC.sub("", name).title()
        if not role or len(words(name).split()) < 2:
            continue
        key = elysee_id(role)
        original = prior.get((key, name_key(name)), {})
        offices.append({**seat(key, {"name": name, "role": role}, "elysee_staff", ["elysee"], ELYSEE), **original})
    if len({row["office_id"] for row in offices}) < 7:
        raise ValueError("Élysée office list is incomplete")
    return offices


def parse_government(raw, reference):
    html = raw.decode("utf-8", errors="replace")
    sections = re.split(r"<h3\b[^>]*>", html, flags=re.I)
    by_key = {row["office_id"]: row for row in reference}
    by_title = {row["title_key"]: row for row in reference if row.get("title_key")}
    ministers = []
    premier = []
    for section in sections[1:]:
        heading, sep, tail = section.partition("</h3>")
        if not sep:
            continue
        name = text_of(heading)
        role = re.search(r"<p\b[^>]*>(.*?)</p>", tail, re.I | re.S)
        title = text_of(role[1]) if role else ""
        normalized = words(title)
        if not normalized.startswith(("premier ministre", "ministre", "garde des sceaux")):
            continue
        if len(words(name).split()) < 2:
            continue
        profile = re.search(r'href="(/personnalite/[^"#]+)"', heading + tail[:900])
        row = {"name": name, "role": title, "source_url": urljoin(GOVERNMENT, profile[1]) if profile else GOVERNMENT}
        if normalized.startswith("premier ministre"):
            premier.append(seat("prime_minister", row, "premiership", ["matignon"], title_pattern=CORE_TITLES["prime_minister"]))
            continue
        delegate = normalized.startswith("ministre delegue")
        scope = minister_scope(title) if not delegate else None
        match = by_title.get(normalized) or (by_key.get(f"minister:{scope}") if scope else None)
        if match and match["person_id"] == name_key(name):
            row["role"] = match["role"]
            row["since"] = match.get("since")
        office_id = match["office_id"] if match else minister_id(title, delegate)
        ministers.append({**seat(office_id, row, "ministers", ["government", *([scope] if scope else [])],
                                 title_pattern=minister_title(scope)), "title_key": normalized})
    if len({row["office_id"] for row in ministers}) < 12 or len({row["person_id"] for row in premier}) != 1:
        raise ValueError("Government office list is incomplete")
    return list({(row["office_id"], row["person_id"]): row for row in ministers}.values()), premier[:1]


def parse_senate_groups(raw, reference):
    html = raw.decode("utf-8", errors="replace")
    by_link = {row["group_key"]: row for row in reference if row.get("group_key")}
    by_id = {row["office_id"]: row for row in reference}
    offices = []
    for block in re.findall(r"<tr\b[^>]*>(.*?)</tr>", html, re.I | re.S):
        heading = re.search(r'<th\b[^>]*scope="row"[^>]*>\s*<a href="([a-z]+\.html)">(.*?)</a>', block, re.I | re.S)
        leader = re.search(r"<td\b[^>]*>\s*Pr[ée]sident(?:e)?(?:&nbsp;|\s)*:\s*(.*?)</td>", block, re.I | re.S)
        if not heading or not leader:
            continue
        name = HONORIFIC.sub("", text_of(leader[1])).title()
        if len(words(name).split()) < 2:
            continue
        group = re.sub(r"^Groupe (?:du )?", "", text_of(heading[2]), flags=re.I)
        key = f"senate:{slug(group)}"
        old = by_link.get(heading[1]) or by_id.get(key)
        if old:
            key = old["office_id"]
        row = {"name": name, "role": f"{group} 원내대표",
               "since": old.get("since") if old and old["person_id"] == name_key(name) else None}
        offices.append({**seat(key, row, "senate", ["senate", "parliament"], urljoin(SENATE_GROUPS, heading[1]),
                               title_pattern=group_title(group)), "group_key": heading[1]})
    if len({row["office_id"] for row in offices}) < 7:
        raise ValueError("Senate group list is incomplete")
    speaker = next((row for row in reference if row["office_id"] == "senate_speaker"), None)
    return [*offices, *([speaker] if speaker else [])]


def parse_assembly_groups(raw, reference, day):
    offices = []
    by_group = {row["group_key"]: row["office_id"] for row in reference if row.get("group_key")}
    known_groups = {row["office_id"] for row in reference}
    with ZipFile(BytesIO(raw)) as archive:
        files = [item for item in archive.infolist()
                 if re.fullmatch(r"json/(?:acteur/PA|organe/PO)\d+\.json", item.filename) and item.file_size <= 2_000_000]
        groups = {}
        for item in files:
            if not item.filename.startswith("json/organe/"):
                continue
            org = json.loads(archive.read(item))["organe"]
            if org["codeType"] == "GP":
                groups[org["uid"]] = (org["libelle"], org.get("libelleAbrege"))
        for item in files:
            if not item.filename.startswith("json/acteur/"):
                continue
            actor = json.loads(archive.read(item))["acteur"]
            person = actor["etatCivil"]["ident"]
            mandates = (actor.get("mandats") or {}).get("mandat") or []
            if isinstance(mandates, dict):
                mandates = [mandates]
            for mandate in mandates:
                kind = mandate["typeOrgane"]
                if kind not in {"BUREAU", "GP"} or (mandate.get("infosQualite") or {}).get("codeQualite") != "Président":
                    continue
                start = mandate.get("datePriseFonction") or mandate.get("dateDebut")
                if not start or start > day or (mandate.get("dateFin") and day >= mandate["dateFin"]):
                    continue
                group = (mandate.get("organes") or {}).get("organeRef")
                if kind == "GP" and not isinstance(group, str):
                    continue
                if kind == "GP" and group not in groups:
                    continue
                name = f"{person['prenom']} {person['nom']}"
                if kind == "GP":
                    group_name, abbreviation = groups[group]
                    conventional_key = f"assembly:{slug(group_name)}"
                    key = by_group.get(group) or (conventional_key if conventional_key in known_groups else f"assembly:{group}")
                    role, pattern = f"{group_name} 원내대표", group_title(group_name, abbreviation)
                else:
                    key, role, pattern = "assembly_speaker", "하원의장", CORE_TITLES["assembly_speaker"]
                url = f"https://www.assemblee-nationale.fr/dyn/deputes/{Path(item.filename).stem}"
                office = seat(key, {"name": name, "role": role, "since": start}, "assembly",
                              ["assembly", "parliament"], url, title_pattern=pattern)
                if kind == "GP":
                    office["group_key"] = group
                offices.append(office)
    unique = {(row["office_id"], row["person_id"]): row for row in offices}
    if len({row["office_id"] for row in unique.values()}) < 8 or not any(row["office_id"] == "assembly_speaker" for row in unique.values()):
        raise ValueError("Assembly group list is incomplete")
    return list(unique.values())


def load_assembly_archive(reader):
    try:
        index = reader(ASSEMBLY_CATALOG).decode("utf-8", errors="replace")
        path = re.search(ASSEMBLY_PATH, index)
    except OSError:
        path = None
    return reader(urljoin(ASSEMBLY_CATALOG, path[0] if path else ASSEMBLY_CURRENT))


def sync_offices(data, previous, day, reader):
    old_rosters = previous.get("office_rosters", {})
    older_input = data["as_of"] < previous.get("personnel_input", {}).get("as_of", "")
    rosters = ({key: {**row, "status": "stale"} for key, row in old_rosters.items()}
               if older_input else reviewed_offices(data))
    for key, roster in rosters.items():
        old = old_rosters.get(key, {})
        # A rollback of the personnel input must not reinstate an older holder.
        if old.get("reference_date", "") > data["as_of"]:
            rosters[key] = {**old, "status": "stale"}
        else:
            roster["reference_date"] = data["as_of"]

    supplemental = [row for row in rosters["elysee"]["offices"] if row["role"] not in ELYSEE_TITLES.values()
                    and row["office_id"] not in {elysee_id(role) for role in ELYSEE_TITLES.values()}]
    checks = {
        "elysee": (ELYSEE, ("elysee",), lambda raw: (
            parse_elysee(raw, [*rosters["elysee"]["offices"], *old_rosters.get("elysee", {}).get("offices", [])]) + supplemental,
        )),
        "assembly": (ASSEMBLY_CATALOG, ("assembly",), lambda raw: (parse_assembly_groups(
            raw, [*rosters["assembly"]["offices"], *old_rosters.get("assembly", {}).get("offices", [])], day,
        ),)),
        "senate": (SENATE_GROUPS, ("senate",), lambda raw: (parse_senate_groups(
            raw, [*rosters["senate"]["offices"], *old_rosters.get("senate", {}).get("offices", [])],
        ),)),
        "government": (GOVERNMENT, ("government", "prime_minister"), lambda raw: parse_government(
            raw, [*rosters["government"]["offices"], *old_rosters.get("government", {}).get("offices", [])],
        )),
    }
    for source, (url, keys, parse) in checks.items():
        try:
            raw = load_assembly_archive(reader) if source == "assembly" else reader(url)
            results = parse(raw)
        except (OSError, ValueError, KeyError, BadZipFile) as error:
            print(f"FRA roster {source}: {error}")
            for key in keys:
                old = old_rosters.get(key, {})
                if old.get("origin") == "live" and old.get("checked_at", "") >= data["as_of"]:
                    rosters[key] = {**old, "status": "stale"}
            continue
        for key, offices in zip(keys, results):
            roster = rosters[key]
            baseline = {(row["office_id"], row["person_id"]): row for row in roster["offices"] }
            rosters[key] = {**roster, "status": "ok", "origin": "live", "checked_at": day, "source_url": url,
                            "complete": key != "elysee",
                            "offices": [{**row, "since": row.get("since") or baseline.get(
                                (row["office_id"], row["person_id"]), {}).get("since")} for row in offices]}
    history = previous.get("office_terms")
    if history is None:
        history = [{**row, "source": key, "baseline": True}
                   for key, roster in reviewed_offices(data).items() for row in roster["offices"]]
    return rosters, reconcile_terms(history, rosters, day)
