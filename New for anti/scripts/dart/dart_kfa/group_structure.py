"""기업집단 지배구조: 계열회사 간 출자 관계도, 순환출자 · 지주회사 체계 판정.

Edges come only from filings, read off each group member's engine snapshot:

* owner -> company: 사업보고서 '최대주주 및 특수관계인' (hyslrSttus, 보통주) --
  the governance block's control members, with their 관계 label;
* company -> investee: the same company's 종속기업 / 관계기업 tables
  (entities.py), kept only when the investee is a member of the same group.

Nothing is inferred. A member without a snapshot adds no edges of its own,
so the map is as complete as the filers in the group; `coverage` says how
complete. Judgement:

* 순환출자: a cycle of three or more group companies (A -> B -> C -> A);
  two companies holding each other is 상호출자 (공정거래법 제21조 금지 대상).
* 지주회사 체계: no cycle, and the apex company (no group company owns it)
  is registered under KSIC 64992 지주회사 (or 7151x 회사 본부).
* 그 밖: 계열사 간 출자 -- the apex is an operating company (삼성물산).
"""
from __future__ import annotations

import re

from .entities import LEGAL_TAIL
from .subsidiaries import _clean_name

# Korean registers a Latin acronym under its letter-by-letter Hangul reading
# (SK하이닉스 / 에스케이하이닉스); keys use the reading so both spellings meet.
LETTERS = dict(zip("abcdefghijklmnopqrstuvwxyz",
                   "에이 비 씨 디 이 에프 지 에이치 아이 제이 케이 엘 엠 엔 오 피 큐 알 에스 티 유 브이 더블유 엑스 와이 제트".split()))
HOLDING_KSIC = re.compile(r"^(64992|7151)")
# 포스코홀딩스·동국홀딩스 file under their old 사업 업종코드; the name is how a 지주회사 announces itself
HOLDING_NAME = re.compile(r"홀딩스|지주|holdings", re.I)
FOUNDATION = re.compile(r"재단|학원|법인|장학|복지회")
# 우호지분으로 보는 계약: 공시된 의결권·경영 공조. 담보·질권·교환사채·처분위임은 돈 거래라 빼다
ALLY_CONTRACT = re.compile(r"의결권|공동보유|공동행사|투자합의|경영협력|주주간")
SHOW_TOP = 24


def key(name: str) -> str:
    # '(특별계정)' / '(우선주)' are the same company; 'Ltd' / 'Limited' tails differ between tables
    k = re.sub(r"\((우선주|보통주|구\s*[^)]*)\)", "", _clean_name(name or ""))
    k = re.sub(r"\((유|유한|사|재|합|합자)\)|유한책임회사|유한회사|합자회사|사단법인|재단법인", "", k)   # 법인 형태
    k = re.sub(r"[\s.,·()\-]", "", k).lower()
    k = LEGAL_TAIL.sub("", k) or k
    return "".join(LETTERS.get(ch, ch) for ch in k.replace("&", "앤"))


def _rows(block) -> list[dict]:
    if isinstance(block, dict):
        return block.get("rows") or []
    return block or []


def structure(group: dict, snaps: dict[str, dict], assets_by_name: dict[str, float] | None = None) -> dict:
    """group: one entry of groups.json; snaps: corp_code -> engine snapshot for the
    group's filers that have one."""
    members = {key(m["name"]): m for m in group.get("members") or [] if m.get("name")}

    def resolve(k: str, name: str) -> str:
        """'삼성생명' (삼성화재's 최대주주 table) is the member '삼성생명보험': accept a prefix match
        when exactly one member fits. A 보험사 특별계정 is policyholders' money, never the company."""
        if k in members or "특별계정" in name or len(k) < 3:
            return k
        # only a shortened form of a member ('삼성생명' -> '삼성생명보험'); a longer name that merely
        # starts with a member is a different body ('대한항공사우회' is the employees' association).
        # Several fits: the shortest, if what it adds is a few characters (삼성생명보험 over 삼성생명서비스손해사정).
        hits = sorted((m for m in members if m.startswith(k)), key=len)
        if len(hits) == 1 or (hits and len(hits[0]) - len(k) <= 4 and len(hits[1]) - len(k) > 4):
            return hits[0]
        return k
    corp_of = {}
    for f in group.get("filers") or []:
        snap = snaps.get(f["corp_code"])
        if snap:
            corp_of[key(snap.get("entity") or f.get("entity") or "")] = f["corp_code"]
    nodes: dict[str, dict] = {}

    def node(k: str, name: str, kind: str) -> str:
        n = nodes.setdefault(k, {"name": name, "kind": kind})
        if kind == "company":
            n["kind"] = "company"
        return k

    for k, m in members.items():
        node(k, m["name"], "company")
        nodes[k]["listed"] = bool(m.get("listed"))
    edges: dict[tuple[str, str], dict] = {}
    with_owners = 0
    # A group member's 종속기업 is controlled by the group even when it is overseas and so not on
    # the 공정위 계열회사 list. It joins the map only when it holds shares of a group company:
    # 고려아연 -> Sun Metals Holdings (호주) -> 영풍 10.72% closes a loop the domestic list misses.
    controlled: dict[str, tuple[str, str, float]] = {}
    for corp, snap in snaps.items():
        me = key(snap.get("entity") or "")
        for r in _rows(snap.get("subsidiaries")):
            k = key(r.get("name") or "")
            if k and k not in members and k != me and (r.get("ownership") or 0) > 0.5:
                controlled.setdefault(k, (me, r["name"], r["ownership"]))
    holders_of: dict[str, list[tuple[str, str, float, str]]] = {}
    for corp, snap in snaps.items():
        me = key(snap.get("entity") or "")
        for h in (snap.get("governance") or {}).get("major_holders") or []:
            for x in h.get("related") or []:
                if (x.get("ratio") or 0) > 0 and (x.get("shares") or 0) > 0:
                    holders_of.setdefault(me, []).append((resolve(key(x["name"]), x["name"]), x["name"], x["ratio"], h.get("date") or ""))
    def overseas(k: str, name: str) -> None:
        """A controlled non-member (해외 종속기업) that holds group shares: company node + parent edge."""
        node(k, name, "company")
        nodes[k]["overseas"] = True
        parent, _, own = controlled[k]
        edges.setdefault((parent, k), {"ratio": own, "source": "종속기업"})

    for corp, snap in snaps.items():
        me = key(snap.get("entity") or "")
        if me not in members:
            continue
        nodes[me].update(corp_code=corp, holding=bool(HOLDING_KSIC.match(snap.get("induty_code") or "")
                                                      or HOLDING_NAME.search(nodes[me]["name"])),
                         induty_code=snap.get("induty_code"))
        control = (snap.get("governance") or {}).get("control") or {}
        if control.get("members"):
            with_owners += 1
        for m in control.get("members") or []:
            if not (m.get("ratio") or 0) > 0:
                continue
            ok = resolve(key(m["name"]), m["name"])
            if ok == me:
                continue
            if ok in controlled and ok not in members:
                overseas(ok, m["name"])
            rel = m.get("relation") or ""
            # '특수관계인(비영리법인 임원)' is a person who sits on a foundation's board, not the foundation
            is_foundation = FOUNDATION.search(m["name"]) or (FOUNDATION.search(rel) and "임원" not in rel)
            kind = "company" if ok in members or ok in controlled else ("foundation" if is_foundation else
                                                     ("other" if re.search(r"㈜|\(주\)|주식회사|보험|은행|투자|홀딩스", m["name"]) else "person"))
            node(ok, re.sub(r"\(주\)|㈜|주식회사", "", m["name"]).strip(), kind)
            edges[(ok, me)] = {"ratio": m["ratio"], "source": "최대주주 현황", "relation": m.get("relation")}
        # the 최대주주 table names a 보험사's 특별계정 as such; the 5% report of the same holding
        # often drops the label ('삼성생명보험' 80,240주 in 삼성물산's report = 특별계정)
        special = {resolve(key(re.sub(r"\(?특별계정\)?", "", m["name"])), m["name"].replace("특별계정", ""))
                   for m in control.get("members") or [] if "특별계정" in m["name"]}
        for hk, hname, ratio, date in holders_of.get(me, []):
            if hk == me or hk in special or not (hk in members or hk in controlled):
                continue
            if hk in controlled and hk not in members:
                overseas(hk, hname)
            edges.setdefault((hk, me), {"ratio": ratio, "source": f"대량보유 보고 {date}".strip()})
        for block, label in ((snap.get("subsidiaries"), "종속기업"), (snap.get("associates"), "관계기업")):
            for r in _rows(block):
                ik = resolve(key(r.get("name") or ""), r.get("name") or "")
                if ik == me or ik not in members or not (r.get("ownership") or 0) > 0:
                    continue
                # the investee's own 최대주주 table (보통주, filed by it) wins over the investor's note
                edges.setdefault((me, ik), {"ratio": r["ownership"], "source": label})

    # 규모 (자산총계): 회사 자신의 공시 > 모회사 주석의 종속·관계기업 요약재무 > 감사보고서(affiliates.json)
    for k, v in (assets_by_name or {}).items():
        mk = resolve(key(k), k)
        if mk in nodes and v:
            nodes[mk].setdefault("assets", v)
    for corp, snap in snaps.items():
        me = key(snap.get("entity") or "")
        ta = (snap.get("governance") or {}).get("total_assets")
        if me in nodes and ta:
            nodes[me]["assets"] = ta
        for block in (snap.get("subsidiaries"), snap.get("associates")):
            for r in _rows(block):
                ik = resolve(key(r.get("name") or ""), r.get("name") or "")
                if ik in nodes and r.get("assets") and not nodes[ik].get("corp_code"):
                    nodes[ik]["assets"] = max(nodes[ik].get("assets") or 0, r["assets"])
    # 주주 세 갈래: 지배(최대주주·특수관계인 = 위 edges) / 우호(공시된 공동보유·의결권 합의) / 그 밖의 대주주
    for corp, snap in snaps.items():
        me = key(snap.get("entity") or "")
        if me not in nodes:
            continue
        g = snap.get("governance") or {}
        inside = {key(m["name"]) for m in (g.get("control") or {}).get("members") or []} | set(members) | {me}
        friendly, other = {}, {}
        # 우호는 지배 측이 낸 보고서에서만: 외부 펀드끼리의 공동보유(LG생활건강의 Silchester 펀드들)는 우호가 아니다
        ctrl_basis = " ".join((b.get("basis") or "") + " " + (b.get("label") or "") for b in g.get("blocs") or [] if b.get("control"))
        for h in g.get("major_holders") or []:
            rk = key(h.get("reporter") or "")
            if not (rk in inside or (h.get("reporter") and h["reporter"] in ctrl_basis)):
                continue
            related = {key(x["name"]): x for x in h.get("related") or []}
            for x in related.values():
                if x.get("joint") and key(x["name"]) not in inside and (x.get("ratio") or 0) > 0:
                    friendly[key(x["name"])] = {"name": x["name"], "ratio": x["ratio"],
                                                "basis": f"{h.get('reporter')}의 대량보유 보고 공동보유자 ({h.get('date')})"}
            for c in h.get("contracts") or []:
                if not ALLY_CONTRACT.search(c.get("type") or ""):
                    continue
                for cp in re.split(r"[,·]", c.get("counterparty") or ""):
                    ck = key(cp)
                    if len(ck) < 2 or ck in inside or ck in friendly or re.search(r"특수관계인|특별관계인|공동보유자|^\s*\(?주\d|\d+\s*인|외\s*\d", cp):
                        continue
                    x = related.get(ck) or {}
                    if re.search(r"본인|친족|임원|계열|특수관계|최대주주|배우자|자녀", x.get("relation") or ""):
                        continue                      # 장형진 '계열회사 임원': the reporter's own side, i.e. 지배
                        continue
                    friendly[ck] = {"name": cp.strip(), "ratio": x.get("ratio"),
                                    "basis": f"{c.get('type')} ({h.get('reporter')}, {h.get('date')})"}
        for b in g.get("blocs") or []:
            if b.get("control") or b.get("dispersed") or key(b.get("label") or "") in friendly \
                    or resolve(key(b.get("label") or ""), b.get("label") or "") in inside:   # 엘지씨엔에스의 'LG' = 그룹 지주
                continue
            other[key(b["label"])] = {"name": b["label"], "ratio": b.get("ratio"), "side": b.get("side"),
                                      "basis": b.get("basis")}
        for x in (g.get("five_pct") or {}).get("holders") or []:
            xk = key(x["name"])
            if xk in inside or xk in friendly or xk in other or any(xk in key(o["name"]) for o in other.values()):
                continue
            other[xk] = {"name": x["name"], "ratio": x["ratio"], "side": "esop" if x.get("kind") == "esop" else "neutral",
                         "basis": f"사업보고서 5% 이상 주주 ({(g.get('five_pct') or {}).get('as_of')})"}
        if friendly or other:
            nodes[me]["holders"] = {"friendly": sorted(friendly.values(), key=lambda x: -(x["ratio"] or 0))[:6],
                                    "other": sorted(other.values(), key=lambda x: -(x["ratio"] or 0))[:6]}

    company = {k for k, n in nodes.items() if n["kind"] == "company"}
    adj: dict[str, list[str]] = {}
    for (a, b) in edges:
        if a in company and b in company:
            adj.setdefault(a, []).append(b)

    # Tarjan: strongly connected components of two or more companies are 출자 고리
    index, low, stack, on, sccs, counter = {}, {}, [], set(), [], [0]

    def visit(v):
        index[v] = low[v] = counter[0]; counter[0] += 1
        stack.append(v); on.add(v)
        for w in adj.get(v, []):
            if w not in index:
                visit(w); low[v] = min(low[v], low[w])
            elif w in on:
                low[v] = min(low[v], index[w])
        if low[v] == index[v]:
            comp = []
            while True:
                w = stack.pop(); on.discard(w); comp.append(w)
                if w == v:
                    break
            if len(comp) > 1:
                sccs.append(comp)

    for v in sorted(company):
        if v not in index:
            visit(v)
    def loop(comp: list[str]) -> list[str]:
        """The cycle a reader should see: the one whose thinnest link is thickest (a 0.06%
        cross-holding also closes loops, but 영풍 27% -> 고려아연 -> Sun Metals 10.7% is the story)."""
        inside = set(comp)
        best, best_min = None, -1.0
        for t in sorted({edges[(a, b)]["ratio"] for a in comp for b in adj.get(a, []) if b in inside}, reverse=True):
            for start in comp:
                prev, queue = {start: None}, [start]
                while queue:
                    v = queue.pop(0)
                    for w in adj.get(v, []):
                        if w not in inside or edges[(v, w)]["ratio"] < t:
                            continue
                        if w == start:
                            path, x = [start], v
                            while x is not None and x != start:
                                path.append(x); x = prev[x]
                            path = [start] + path[1:][::-1]
                            if t > best_min:
                                best, best_min = path, t
                            queue = []
                            break
                        if w not in prev:
                            prev[w] = v; queue.append(w)
            if best:
                return best
        return comp

    cycles = []
    for c in sccs:
        path = loop(c)
        links = [{"from": nodes[a]["name"], "to": nodes[b]["name"], "ratio": round(edges[(a, b)]["ratio"], 4),
                  "source": edges[(a, b)]["source"]} for a, b in zip(path, path[1:] + path[:1])]
        cycles.append({"kind": "상호출자" if len(path) == 2 else "순환출자", "path": [nodes[k]["name"] for k in path],
                       "links": links, "component": len(c),
                       "via_overseas": [nodes[k]["name"] for k in path if nodes[k].get("overseas")]})

    def reach(v, seen=None):
        seen = seen if seen is not None else set()
        for w in adj.get(v, []):
            if w not in seen:
                seen.add(w); reach(w, seen)
        return seen

    # apex: a company no other group company owns, judged on the graph with each 고리 collapsed
    # to one node (inside a loop everyone is owned by someone)
    comp_of = {k: i for i, c in enumerate(sccs) for k in c}
    cid = lambda k: comp_of.get(k, k)
    owned = {cid(b) for (a, b) in edges if a in company and b in company and cid(a) != cid(b)}
    roots = [k for k in company if cid(k) not in owned and adj.get(k)]
    apex = max(roots, key=lambda k: (len(reach(k)), nodes[k].get("listed", False)), default=None)
    def top_owner_is_family(k):
        # only call a 사업회사 the de-facto 지주 when its own 최대주주 table is in and nobody
        # above it is a company: without that table the 'apex' may just be the highest filer
        # we have (기아 for 현대자동차 before 현대차's table arrives)
        ups = sorted(((e["ratio"], nodes[a]["kind"]) for (a, b), e in edges.items() if b == k), reverse=True)
        return bool(ups) and ups[0][1] in ("person", "foundation")

    if any(c["kind"] == "순환출자" for c in cycles):
        kind = "circular"
    elif apex and nodes[apex].get("holding"):
        kind = "holding"
    elif apex and not cycles and len(reach(apex)) >= 3 and top_owner_is_family(apex) and \
            len(direct := {b for (a, b) in edges if a == apex and b in company}) * 3 >= len(reach(apex)) * 2:
        # a 사업회사 that itself holds (almost) every affiliate directly, with no 계열사 owning
        # another in between: 교보생명 holds all 14 it reaches. A 지주회사 in function, not in law
        # (공정거래법 지주회사 = 자회사 주식가액 ≥ 자산총액 50%, which a 보험사's balance sheet never is)
        kind = "operating_holding"
    elif apex:
        kind = "cross"
    else:
        kind = "unknown"
    apex_owners = sorted(({"name": nodes[a]["name"], "kind": nodes[a]["kind"], "ratio": e["ratio"], "relation": e.get("relation")}
                          for (a, b), e in edges.items() if b == apex), key=lambda x: -x["ratio"])[:8] if apex else []
    # 관계도에 그릴 회사: 상장 여부가 아니라 규모. 자산 상위 SHOW_TOP곳 + 정점 + 고리에 든 회사,
    # 그리고 그 회사들까지 이어지는 출자 사슬(가장 큰 지분으로 한 단계씩 위로)
    sized = sorted((k for k in company if nodes[k].get("assets")), key=lambda k: -nodes[k]["assets"])
    show = set(sized[:SHOW_TOP]) | ({apex} if apex else set()) | {k for c in sccs for k in c}
    parents = {}
    for (a, b), e in edges.items():
        if a in company and b in company and e["ratio"] > (parents.get(b, (None, -1))[1]):
            parents[b] = (a, e["ratio"])
    for k in list(show):
        seen = {k}
        while k in parents and parents[k][0] not in seen:
            k = parents[k][0]; seen.add(k); show.add(k)
    for k in show:
        nodes[k]["show"] = True
    used = {k for ab in edges for k in ab} | ({apex} if apex else set())
    return {
        "name": group.get("name"), "kind": kind,
        "apex": {"key": apex, "name": nodes[apex]["name"], "corp_code": nodes[apex].get("corp_code"),
                 "holding": bool(nodes[apex].get("holding")), "reach": len(reach(apex)),
                 "direct": sum(1 for (a, b) in edges if a == apex and b in company)} if apex else None,
        "apex_owners": apex_owners, "cycles": cycles,
        "holdings": sorted(nodes[k]["name"] for k in company if nodes[k].get("holding")),
        "nodes": {k: nodes[k] for k in sorted(used)},
        "edges": [{"from": a, "to": b, "ratio": round(e["ratio"], 4), "source": e["source"]}
                  for (a, b), e in sorted(edges.items())],
        "coverage": {"members": len(members), "filers": len(group.get("filers") or []),
                     "with_snapshot": sum(1 for f in group.get("filers") or [] if f["corp_code"] in snaps),
                     "with_owners": with_owners},
    }
