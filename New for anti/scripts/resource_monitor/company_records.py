"""Pinned GLEIF records. Only published, active consolidation links can identify a parent."""
import json

from fetch_gem import GLEIF, SOURCES, verify


def raw(cache, key):
    content = (cache / SOURCES[key]["public_file"]).read_bytes()
    verify(key, content)
    return content


def company(cache, lei, directory=GLEIF):
    key = "gleif_" + lei
    record = json.loads(raw(cache, key + "_entity"))["data"]
    parent = json.loads(raw(cache, key + "_ultimate"))["data"]["attributes"]
    attributes = record["attributes"]
    entity, reg = attributes["entity"], attributes["registration"]
    links = record["relationships"]["ultimate-parent"]["links"]
    if (record["id"] != lei or entity["legalName"]["name"] != directory[lei]["legal_name"]
            or reg["status"] == "DUPLICATE" or SOURCES[key + "_ultimate"]["url"] not in links.values()):
        raise ValueError(lei)
    out = dict(legal_name=entity["legalName"]["name"], jurisdiction=entity["jurisdiction"],
               legal_address_country=entity["legalAddress"]["country"],
               headquarters_country=entity["headquartersAddress"]["country"],
               entity_status=entity["status"], registration_status=reg["status"],
               updated=reg["lastUpdateDate"], ultimate_accounting_parent=None,
               reporting_exception=None, sources=[key + "_entity", key + "_ultimate"])
    if "relationship" in parent:
        r = parent["relationship"]
        if (r["startNode"] != {"id": lei, "type": "LEI"} or r["endNode"]["type"] != "LEI"
                or r["endNode"]["id"] not in directory or r["status"] != "ACTIVE"
                or r["type"] != "IS_ULTIMATELY_CONSOLIDATED_BY" or parent["validTo"]
                or parent["registration"]["status"] not in ("PUBLISHED", "LAPSED")):
            raise ValueError(lei)
        if parent["registration"]["status"] == "LAPSED":
            out["relationship_review"] = "LAPSED"
            return out
        out["ultimate_accounting_parent"] = dict(lei=r["endNode"]["id"], periods=r["periods"],
                                                 updated=parent["registration"]["lastUpdateDate"])
    elif (parent["lei"] == lei and parent["category"] == "ULTIMATE_ACCOUNTING_CONSOLIDATION_PARENT"
          and not parent["validTo"]):
        out["reporting_exception"] = parent["reason"]
    else:
        raise ValueError(lei)
    return out
