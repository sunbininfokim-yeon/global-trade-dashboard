"""Keep office ownership separate from person identity and article affiliation."""

import re
from collections import defaultdict

FORMER = r"(?:former|ex|then|outgoing|previous|retired)"
TITLE = r"(?:secretary|leader|chair|minister|director|president|whip|speaker|advis[eo]r|governor|general|chief|head|officer)"
FORMER_PREFIX = re.compile(rf"\b{FORMER}(?:[- ]+(?:us|u\.s\.|uk|u\.k\.|british|american|acting))*[- ]+$", re.I)
TITLE_WORD = re.compile(rf"\b{TITLE}\b", re.I)
FORMER_POSITION = re.compile(rf"\b{FORMER}[ -]+(?:\w+ +){{0,4}}{TITLE} +(?:of|at|for) +(?:the +)?$", re.I)
POSSESSIVE_FORMER = re.compile(rf"^(?:['’]s)? +{FORMER}[ -]+", re.I)


def independent_reference(rule, text):
    for hit in rule.finditer(text):
        before = text[max(0, hit.start() - 70):hit.start()]
        if (not TITLE_WORD.search(hit[0]) and not FORMER_PREFIX.search(before)
                and not FORMER_POSITION.search(before) and not POSSESSIVE_FORMER.search(text[hit.end():])):
            return True
    return False


def has_current_title(rule, text):
    return any(not FORMER_PREFIX.search(text[max(0, hit.start() - 50):hit.start()]) for hit in rule.finditer(text))


def reconcile_terms(previous, rosters, today):
    """Only a successfully read official roster can replace a holder."""
    history = list(previous)
    for source, roster in rosters.items():
        if roster["status"] not in {"ok", "reference", "ended"}:
            continue
        effective = roster.get("effective_on") or today
        observed = {(row["office_id"], row["person_id"]): row for row in roster["offices"] if row["person_id"]}
        current = {(row["office_id"], row["person_id"]): row for row in history
                   if row["source"] == source and not row.get("until")}
        scopes = set(roster.get("checked_offices", ())) | {row["office_id"] for row in roster["offices"]}
        complete = roster.get("complete", False)
        changed = defaultdict(list)
        for (office_id, person_id), row in observed.items():
            if (office_id, person_id) not in current:
                changed[office_id].append(row.get("since") or today)
        next_history = []
        for row in history:
            office_id = row["office_id"]
            key = (office_id, row["person_id"])
            if row["source"] != source or row.get("until") or not (complete or office_id in scopes):
                next_history.append(row)
            elif key not in observed:
                until = min(changed[office_id], default=effective)
                next_history.append({**row, "until": max(until, row.get("since") or until)})
        had_verified_history = any(row["source"] == source and not row.get("baseline") for row in history)
        for key, row in observed.items():
            old = current.get(key)
            since = row.get("since")
            if not since:
                if old:
                    since = old.get("since")
                elif had_verified_history or any(term["office_id"] == row["office_id"] for term in history):
                    since = today
            next_history.append({**row, "source": source, "since": since, "until": None})
        history = next_history
    return history


def person_terms(history):
    terms = defaultdict(list)
    for office in history:
        terms[office["person_id"]].append(office)
    return terms


def is_in_term(term, day):
    return (not term.get("since") or term["since"] <= day) and (not term.get("until") or day < term["until"])


def office_scopes(people, affiliations, day):
    return list(dict.fromkeys(
        scope for person in people if person.get("match") != "search"
        for seat in affiliations.get(person["id"], ()) if is_in_term(seat, day)
        for scope in seat["institutions"]
    ))


def expired_office_scopes(people, affiliations, day):
    live = set(office_scopes(people, affiliations, day))
    return {
        scope for person in people if person.get("match") != "search"
        for term in affiliations.get(person["id"], ())
        if term.get("until") and term["until"] <= day
        for scope in term["institutions"]
    } - live
