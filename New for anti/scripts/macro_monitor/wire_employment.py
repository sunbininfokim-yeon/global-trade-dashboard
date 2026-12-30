#!/usr/bin/env python3
"""고용 tab: move the employment cards onto it, add the missing ones, attach employment by industry.
See macro_monitor/employment.py.

    python3 wire_employment.py

Runs after the country wires (it moves cards they create) and before wire_card_news.py. Keyless except Korea
(ECOS_API_KEY; without it the cached series are used). A source that fails leaves that country's previous cards.
"""

from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from macro_monitor import employment as em  # noqa: E402
from macro_monitor import kr_public_series as krs  # noqa: E402
from macro_monitor import us_public_series as ups  # noqa: E402
from macro_monitor import world_public_series as wps  # noqa: E402

PACK = ROOT.parent.parent / "public" / "data" / "macro_monitor_v1.json"
KR_CACHE = ROOT / "config" / "kr_employment_series_v1.json"


def prefetch(ids: list[str]) -> dict[str, object]:
    def one(sid):
        try:
            return ups.fetch_fred(sid)
        except Exception as exc:  # noqa: BLE001 -- raised again where the series is used
            return exc
    with ThreadPoolExecutor(4) as ex:
        return dict(zip(ids, ex.map(one, ids)))


def main() -> int:
    text = PACK.read_text(encoding="utf-8")
    pack = json.loads(text)
    by = {c["iso3"]: c for c in pack["countries"]}
    now, changed, errors = ups.now_iso(), [], []

    def attempt(name, fn):
        try:
            for card in fn() or []:
                changed.append(f"{name}:{card}")
        except Exception as exc:  # noqa: BLE001 -- one source must not take the others down
            errors.append(f"{name}: {str(exc)[:200]}")

    if em.ensure_tab(pack):
        changed.append("(tab)")
    got = prefetch(["PAYEMS", "USPRIV", "ADPMNUSNERSA", *(s for _, s, _ in em.BLS_ROWS), *(f"ADPMIND{k}NERSA" for _, k in em.ADP_ROWS),
                    *(s.source[5:] for s in em.US_SPECS.values() if s.id != "adp_private")])

    def fred(sid):
        if isinstance(got[sid], Exception):
            raise got[sid]
        return got[sid]

    for cid, spec in em.US_SPECS.items():
        attempt("USA", lambda: [cid] if em.put(by["USA"], spec, em.us_series(cid, fred), [], cid, now) else [])
    attempt("USA", lambda: [c for c, ps in em.us_panels(fred).items() if em.put(by["USA"], None, None, ps, c, now)])

    def korea():
        cache, updates = krs.load_cache(KR_CACHE), {}
        reader = krs.ecos_reader(cache, updates)
        cards, ind = em.kr_build(lambda code, sa: reader(em.KR_STAT, "M", (code, em.KR_SA if sa else em.KR_NSA))[0])
        done = [c for c, pts in cards.items()
                if em.put(by["KOR"], em.KR_SPECS[c], pts, [ind] if c == "employment_change" else [], c, now)]
        if updates:
            krs.save_cache(cache, updates, now, KR_CACHE)
        return done
    attempt("KOR", korea)

    def quarterly(iso3, fn, source, url, label):
        total, ind = fn()
        spec = None if iso3 in ("CAN", "AUS") else em.change_spec(iso3, source, url, label)
        return ["employment_change"] if em.put(by[iso3], spec, em.diff(total) if spec else None, [ind], "employment_change", now) else []
    for iso3 in em.EU_GEO:
        attempt(iso3, lambda: quarterly(iso3, lambda: em.eu_country(iso3), "eurostat:namq_10_a10_e", em.EU_PAGE, "Eurostat"))
    attempt("GBR", lambda: quarterly("GBR", em.gb_country, "ons:JOBS02", em.GB_PAGE, "영국 통계청(ONS)"))
    attempt("CAN", lambda: quarterly("CAN", em.ca_country, "", "", ""))
    oecd: dict = {}
    attempt("OECD", lambda: oecd.update(em.parse_oecd(wps._get(em.OECD_URL.format(geo="+".join(em.OECD_ISO))).decode("utf-8-sig"))))
    for iso3 in em.OECD_ISO if oecd else ():
        attempt(iso3, lambda: quarterly(iso3, lambda: em.oecd_country(oecd[iso3]), "oecd:DF_IALFS_EMP_ISIC4_Q", em.OECD_PAGE, "OECD"))

    def rate(iso3, read, source, url, label):
        spec = ups.Spec("unemployment", "monthly", "%", "pct1", f"실업률(계절조정)입니다. 출처: {label}.", source, (url,), "monthly",
                        label_ko="실업률", chart_type="line")
        return ["unemployment"] if em.put(by[iso3], spec, read(), [], "unemployment", now) else []
    attempt("EMU", lambda: rate("EMU", lambda: wps.read_eurostat("une_rt_m", "format=JSON&unit=PC_ACT&s_adj=SA&age=TOTAL&sex=T&geo=EA21&sinceTimePeriod=2014-01"),
                                "eurostat:une_rt_m", "https://ec.europa.eu/eurostat/databrowser/view/une_rt_m/default/table", "Eurostat"))
    attempt("JPN", lambda: rate("JPN", lambda: ups.fetch_fred("LRHUTTTTJPM156S"), "fred:LRHUTTTTJPM156S",
                                "https://fred.stlouisfed.org/series/LRHUTTTTJPM156S", "일본 총무성 노동력조사(OECD·FRED 경유)"))

    for iso3, c in by.items():
        if em.move_cards(c):
            changed.append(f"{iso3}:(moved)")
        ups.refresh_status_summary(c)
    out = json.dumps(pack, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if out != text:
        PACK.write_text(out, encoding="utf-8")
    print(f"employment: changed {changed or 'none'}")
    for e in errors:
        print(f"  FAILED {e}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
