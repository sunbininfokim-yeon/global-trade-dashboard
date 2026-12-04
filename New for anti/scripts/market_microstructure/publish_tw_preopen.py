#!/usr/bin/env python3
"""Daily publisher for the US -> Taiwan pre-open engine (us_to_tw_preopen.py).

Runs the frozen model, never refits it. Each run:

  live    the next TWSE session whose 09:00 Asia/Taipei open is still ahead,
          once the US session before it has closed. The first live record
          per target is written once (data/forecasts/tw_direction/<T>/first.json)
          and never replaced.
  replay  TWSE sessions after the model froze whose open has already passed
          without a live record -- the same engine run afterwards. Labelled
          "과거 재생 · 사전 예측 아님" on screen, never mixed into live scores.
  settle  every row whose session closed more than an hour ago gets the actual
          open and close versus the previous Taiwan close. A scheduled session
          that never traded (typhoon) is marked no_session and not scored.

Writes public/data/tw_direction_v1.json (display) and
public/data/tw_direction_history_v1.json (forecast vs actual). Schemas are in
scripts/market_microstructure/TW_PREOPEN.md.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

import exchange_calendars as xc
import pandas as pd

import us_to_tw_preopen as eng

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parents[2]
DATA = ROOT / '../../public/data'
DISPLAY = DATA / 'tw_direction_v1.json'
HISTORY = DATA / 'tw_direction_history_v1.json'
ARCHIVE = REPO / 'data' / 'forecasts' / 'tw_direction'
DISPLAY_SCHEMA = 'tw-direction-display-v1'
HIST_SCHEMA = 'tw-direction-history-v1'
NAMES = {'twii': '대만 가권지수', 'tsmc': 'TSMC', 'mediatek': '미디어텍', 'honhai': '훙하이(폭스콘)'}
TICKERS = {'twii': '^TWII', 'tsmc': '2330.TW', 'mediatek': '2454.TW', 'honhai': '2317.TW'}
MAIN = ('twii', 'tsmc')
HEADS = eng.HEADS
SETTLE_DELAY = pd.Timedelta(minutes=60)
US_DELAY = pd.Timedelta(minutes=10)


def tw_time(day: pd.Timestamp, hhmm: str) -> pd.Timestamp:
    return pd.Timestamp(f'{day.date()} {hhmm}', tz=eng.TW_TZ).tz_convert('UTC')


def scheduled_sessions(holidays: dict, start: pd.Timestamp, end: pd.Timestamp) -> pd.DatetimeIndex:
    days = pd.bdate_range(start, end)
    return pd.DatetimeIndex([d for d in days if d.strftime('%Y-%m-%d') not in holidays])


def nyse(start, end):
    return xc.get_calendar('XNYS', start=start, end=end)


def probs(res: dict) -> dict:
    return {k: {h: r[h]['up'] for h in HEADS} for k, r in res['results'].items() if r.get('status') == 'available'}


def write_once(path: Path, doc: dict) -> bool:
    if path.exists():
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', dir=path.parent, delete=False, suffix='.tmp') as f:
        f.write(json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False) + '\n')
    os.chmod(f.name, 0o644)
    try:
        os.link(f.name, path)
    except FileExistsError:
        return False
    finally:
        os.unlink(f.name)
    return True


def score(rows: list[dict]) -> dict:
    """Hit rate and Brier per kind (live / replay), target and head; flat skipped."""
    out = {}
    for kind in ('live', 'replay'):
        out[kind] = {}
        for k in eng.TARGETS:
            out[kind][k] = {}
            for h, key in (('opening', 'open'), ('closing', 'close')):
                n = hit = 0
                brier = 0.0
                for r in rows:
                    if r['kind'] != kind:
                        continue
                    p = (r.get('p') or {}).get(k, {}).get(h)
                    a = ((r.get('actual') or {}).get(k) or {}).get(key)
                    if p is None or a is None or a == 0:
                        continue
                    n += 1
                    y = 1 if a > 0 else 0
                    hit += int((p >= 0.5) == (y == 1))
                    brier += (p - y) ** 2
                out[kind][k][h] = {'n': n, 'hit': hit, 'brier': round(brier / n, 5) if n else None}
    return out


def actuals(frames: dict, day: pd.Timestamp) -> dict | None:
    if day not in frames['twii'].index or pd.isna(frames['twii'].loc[day, 'close_ret']):
        return None
    out = {}
    for k in eng.TARGETS:
        r = frames[k].loc[day]
        if pd.notna(r['open_ret']) and pd.notna(r['close_ret']):
            out[k] = {'open': round(float(r['open_ret']), 6), 'close': round(float(r['close_ret']), 6)}
    return out


def run(directory: Path, model: dict, now: pd.Timestamp, prev: dict | None, holidays: dict,
        archive: Path | None, holiday_note: str) -> tuple[dict, dict, dict]:
    eng.check_model(model)
    hist = prev if prev and prev.get('schema_version') == HIST_SCHEMA else {'rows': []}
    rows = {r['date']: r for r in hist.get('rows', [])}
    frozen = pd.Timestamp(model['trained_through'])
    today_tw = now.tz_convert(eng.TW_TZ).tz_localize(None).normalize()
    quotes_tw = eng.prices(directory, 'twii')
    traded = quotes_tw.dropna(subset=['open', 'close']).index
    last_bar = traded.max()
    sched = scheduled_sessions(holidays, last_bar + pd.Timedelta(days=1), today_tw + pd.Timedelta(days=20))
    sessions = traded.union(sched)
    ny = nyse(frozen - pd.Timedelta(days=20), today_tw + pd.Timedelta(days=30))
    report = {'now': now.isoformat(), 'errors': []}

    # Target: the next session whose open is still ahead.
    upcoming = [d for d in sessions if d >= today_tw and tw_time(d, eng.TW_OPEN) > now]
    target = upcoming[0] if upcoming else None
    frames = eng.panel(directory, extra_targets=[target] if target is not None else [])

    # Replays: sessions after the freeze whose open has passed, no live row.
    for d in traded:
        key = d.strftime('%Y-%m-%d')
        if d <= frozen or tw_time(d, eng.TW_OPEN) > now or (key in rows and rows[key]['kind'] == 'live'):
            continue
        if key in rows and rows[key].get('p'):
            continue
        res = eng.infer(model, directory, d, tw_time(d, '08:00'), True)
        rows[key] = {'date': key, 'kind': 'replay', 'as_of': res['as_of'], 'tw_source_date': res['tw_source_date'],
                     'us_source_date': res['us_source_date'], 'p': probs(res)}
    # A scheduled session that has passed and has no bar (typhoon) is not scored.
    for key, r in rows.items():
        d = pd.Timestamp(key)
        if d not in traded and now > tw_time(d, eng.TW_CLOSE) + pd.Timedelta(hours=20) and d < last_bar:
            r['actual'] = {'status': 'no_session'}

    # Live forecast for the upcoming target.
    live, pending = None, None
    if target is not None:
        key = target.strftime('%Y-%m-%d')
        us_day = ny.sessions[ny.sessions < target][-1]
        us_closed = now >= ny.session_close(us_day) + US_DELAY
        if key in rows and rows[key]['kind'] == 'live':
            live = rows[key]
        elif not us_closed:
            pending = {'target_date': key, 'status': 'pending', 'us_source_date': str(us_day.date()),
                       'note_ko': f'미국 {us_day.date()} 장 마감(06:00 KST 전후) 뒤 07:05 KST에 자동으로 나옵니다.'}
        else:
            try:
                res = eng.infer(model, directory, target, now, False)
                if res['us_source_date'] != str(us_day.date()):
                    raise ValueError(f"US bar for {us_day.date()} not in Yahoo yet (have {res['us_source_date']})")
                if not res['results']['twii'].get('status') == 'available':
                    raise ValueError('TAIEX inputs incomplete: ' + ','.join(res['results']['twii'].get('missing', [])))
                rec = {'date': key, 'kind': 'live', 'as_of': res['as_of'], 'tw_source_date': res['tw_source_date'],
                       'us_source_date': res['us_source_date'], 'p': probs(res),
                       'inputs': {k: r['inputs'] for k, r in res['results'].items() if r.get('status') == 'available'},
                       'adr_premium': res['adr_premium']}
                if archive is not None:
                    path = archive / key / model['model_id'][:16] / 'first.json'
                    if not write_once(path, {**res, 'record_role': 'first_preopen_forecast'}):
                        first = json.loads(path.read_text())   # an earlier live record wins
                        rec.update(as_of=first['as_of'], p=probs(first))
                    report['archive'] = str(path)
                rows[key] = rec
                live = rec
            except (ValueError, KeyError, IndexError) as exc:
                report['errors'].append(f'{type(exc).__name__}: {exc}')
                pending = {'target_date': key, 'status': 'unavailable', 'us_source_date': str(us_day.date()),
                           'note_ko': '입력 자료가 아직 완전하지 않아 다음 실행에서 다시 시도합니다.',
                           'reason': report['errors'][-1]}

    # Settle.
    for key, r in rows.items():
        d = pd.Timestamp(key)
        if (r.get('actual') and r['actual'].get('status') != 'pending') or now < tw_time(d, eng.TW_CLOSE) + SETTLE_DELAY:
            continue
        a = actuals(frames, d)
        if a:
            r['actual'] = a

    ordered = [rows[k] for k in sorted(rows)]
    history = {
        'schema_version': HIST_SCHEMA,
        'generated_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'model_id': model['model_id'], 'trained_through': model['trained_through'],
        'names_ko': NAMES, 'tickers': TICKERS, 'main': list(MAIN),
        'rows': ordered, 'forward_score': score(ordered),
        'oos': {k: {h: {x: v for x, v in model['validation'][k][h].items()} for h in HEADS} for k in eng.TARGETS},
        'notes_ko': [
            '순차 검증(2016~)은 매 분기 그 이전 자료로만 학습한 모델이 그 분기를 맞힌 비율입니다. 동결 모델의 계수와는 다릅니다.',
            '재생은 모델 동결일(학습 마감) 이후 날짜를 나중에 같은 엔진으로 돌린 값이라 사전 예측이 아닙니다. 실시간은 대만 개장(10:00 KST) 전에 기록한 첫 값입니다.',
            '실제값은 대만 전 거래일 종가 대비 시가·종가입니다(배당락 보정). 보합은 채점에서 뺍니다.',
        ],
    }

    head = live or next((r for r in reversed(ordered) if r.get('p')), None)
    display = {
        'schema_version': DISPLAY_SCHEMA,
        'generated_at': history['generated_at'],
        'model_id': model['model_id'], 'trained_through': model['trained_through'],
        'engine': 'us_to_tw_preopen.py v1', 'research_only': True,
        'probability_basis': '대만 전 거래일 종가 대비 다음 거래일 시가(opening)·종가(closing)가 오를 확률. 보합은 학습에서 뺐고, 두 확률을 곱해 경로로 읽지 않습니다.',
        'holiday_source': holiday_note,
        'names_ko': NAMES, 'tickers': TICKERS, 'main': list(MAIN),
    }
    if head:
        cards = []
        for k in eng.TARGETS:
            p = head['p'].get(k)
            if not p:
                continue
            v = model['validation'][k]
            a = (head.get('actual') or {}).get(k) or {}
            cards.append({'key': k, 'ticker': TICKERS[k], 'name_ko': NAMES[k], 'main': k in MAIN,
                          'opening_up': p['opening'], 'closing_up': p['closing'],
                          'actual_open_return': a.get('open'), 'actual_close_return': a.get('close'),
                          'oos_hit': {h: v[h]['hit'] for h in HEADS},
                          'oos_skill_vs_base': {h: v[h]['skill_vs_base'] for h in HEADS}})
        display['latest'] = {'status': 'research_preopen_forecast' if head['kind'] == 'live' else 'retrospective_replay',
                             'target_date': head['date'], 'tw_source_date': head.get('tw_source_date'),
                             'us_source_date': head.get('us_source_date'), 'as_of': head['as_of'],
                             'inputs': head.get('inputs'), 'adr_premium': head.get('adr_premium'), 'cards': cards}
    if pending and (not head or pending['target_date'] != head['date']):
        display['next'] = pending
    report.update(target=str(target.date()) if target is not None else None, live=bool(live),
                  rows=len(ordered), pending=pending)
    return history, display, report


def atomic(path: Path, doc: dict, compact=False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile('w', encoding='utf-8', dir=path.parent, delete=False, suffix='.tmp') as f:
        f.write(json.dumps(doc, ensure_ascii=False, allow_nan=False,
                           **({'separators': (',', ':')} if compact else {'indent': 1})) + '\n')
    os.chmod(f.name, 0o644)
    os.replace(f.name, path)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--model', type=Path, default=eng.MODEL)
    ap.add_argument('--prices', type=Path, help='Yahoo chart JSON folder (default: download now)')
    ap.add_argument('--now', help='override the clock (tests / dry runs)')
    ap.add_argument('--no-holiday-refresh', action='store_true', help='use the committed TWSE snapshot only')
    ap.add_argument('--display', type=Path, default=DISPLAY)
    ap.add_argument('--history', type=Path, default=HISTORY)
    ap.add_argument('--archive', type=Path, default=ARCHIVE)
    ap.add_argument('--no-archive', action='store_true')
    args = ap.parse_args()
    model = json.loads(args.model.read_text())
    eng.check_model(model)
    now = pd.Timestamp(args.now) if args.now else pd.Timestamp.now(tz='UTC')
    if now.tzinfo is None:
        raise SystemExit('--now needs a timezone')
    now = now.tz_convert('UTC')
    year = now.tz_convert(eng.TW_TZ).year
    note = 'TWSE 공식 휴장표 (스냅샷 + 오늘 재확인)'
    try:
        hol = eng.holidays(refresh=not args.no_holiday_refresh, years=[year, year + 1])
    except Exception as exc:  # official page down: keep the reviewed snapshot
        hol = eng.holidays(refresh=False)
        note = f'TWSE 공식 휴장표 스냅샷 (재확인 실패: {type(exc).__name__})'
    if args.no_holiday_refresh:
        note = 'TWSE 공식 휴장표 스냅샷'
    prev = json.loads(args.history.read_text()) if args.history.exists() else None
    with TemporaryDirectory() as tmp:
        directory = args.prices or Path(tmp)
        if not args.prices:
            start = (pd.Timestamp(model['trained_through']) - pd.Timedelta(days=150)).strftime('%Y-%m-%d')
            eng.fetch(directory, start=start)
        history, display, report = run(directory, model, now, prev, hol,
                                       None if args.no_archive else args.archive, note)
    atomic(args.history, history, compact=True)
    atomic(args.display, display)
    lt = display.get('latest') or {}
    print(json.dumps({'target': report['target'], 'live': report['live'], 'rows': report['rows'],
                      'latest': lt.get('target_date'), 'latest_status': lt.get('status'),
                      'cards': {c['key']: [round(c['opening_up'], 3), round(c['closing_up'], 3)] for c in lt.get('cards', [])},
                      'next': display.get('next'), 'errors': report['errors']}, ensure_ascii=False))
    return 2 if report['errors'] else 0


if __name__ == '__main__':
    sys.exit(main())
