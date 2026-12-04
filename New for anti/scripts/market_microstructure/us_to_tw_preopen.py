"""US close -> next Taiwan session direction (pre-open), research only.

v1 engine. Inputs are free, key-less Yahoo daily charts and the official TWSE
holiday schedule; nothing else.

Timing (all exact, never forward-filled across markets):
  T   target TWSE session, opens 09:00 Asia/Taipei (= 10:00 KST)
  S   previous TWSE session (its close is the base for both heads)
  U   last NYSE session dated before T  (closes 05:00/06:00 KST on T)
  U0  last NYSE session dated before S  (already known when S closed)
US features are log returns U0 -> U, i.e. everything the US did after the
Taiwan base close. When no US session falls in between, the move is 0.

Heads, both versus the previous Taiwan close (flat days dropped):
  opening   open(T)  > close(S)
  closing   close(T) > close(S)

Features (fixed before any validation was run; not searched):
  sox, spx, nvda, tsm      US log returns U0 -> U (adjusted closes)
  adr_premium_dev          TSM ADR premium over 5 x 2330.TW at USD/TWD,
                           minus its own mean over the previous 20 sessions
  own_prev                 the target's own S-1 -> S close-to-close return

Validation: quarterly walk-forward from 2016 -- each quarter is scored by a
model fitted only on earlier rows -- against the training base rate and a
TSM-ADR-only model. The frozen artifact is then fitted on all rows through
`trained_through` and never refitted by the daily publisher.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

import numpy as np
import pandas as pd
import requests
from scipy.special import expit
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

SCHEMA = 'us-tw-preopen-v1'
HERE = Path(__file__).resolve().parent
MODEL = HERE / 'models' / 'shadow' / 'us_tw_preopen_20260930_v1.json'
HOLIDAYS = HERE / 'config' / 'twse_holidays.json'

TARGETS = ('twii', 'tsmc', 'mediatek', 'honhai')
SYMBOLS = {'twii': '^TWII', 'tsmc': '2330.TW', 'mediatek': '2454.TW', 'honhai': '2317.TW',
           'sox': '^SOX', 'spx': '^GSPC', 'nvda': 'NVDA', 'tsm': 'TSM', 'usdtwd': 'TWD=X'}
US = ('sox', 'spx', 'nvda', 'tsm')
FEATURES = ['sox', 'spx', 'nvda', 'tsm', 'adr_premium_dev', 'own_prev']
BASELINE = ['tsm']
HEADS = ('opening', 'closing')
ADR_RATIO = 5          # one TSM ADR = five 2330.TW shares
PREMIUM_WINDOW = 20
TW_TZ = 'Asia/Taipei'
TW_OPEN, TW_CLOSE = '09:00', '13:30'


def digest(doc: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in doc.items() if k != 'model_id'},
                                     sort_keys=True, allow_nan=False).encode()).hexdigest()


# --- inputs -----------------------------------------------------------------

def fetch(directory: Path, start: str = '2009-01-01') -> None:
    """Yahoo chart JSON per symbol. An explicit period keeps daily bars."""
    p1 = int(pd.Timestamp(start, tz='UTC').timestamp())
    p2 = int(pd.Timestamp.now(tz='UTC').timestamp()) + 86400
    for key, symbol in SYMBOLS.items():
        r = requests.get('https://query1.finance.yahoo.com/v8/finance/chart/' + quote(symbol, safe=''),
                         params={'period1': p1, 'period2': p2, 'interval': '1d', 'events': 'div,splits'},
                         headers={'User-Agent': 'Mozilla/5.0'}, timeout=30)
        r.raise_for_status()
        (directory / (key + '.json')).write_bytes(r.content)


def fetch_holidays(years, timeout=20) -> dict:
    """Official TWSE holiday schedule (no key). Returns {date: description}."""
    out = {}
    for y in years:
        r = requests.get('https://www.twse.com.tw/rwd/en/holidaySchedule/holidaySchedule',
                         params={'date': f'{y}0101', 'response': 'json'},
                         headers={'User-Agent': 'Mozilla/5.0'}, timeout=timeout)
        r.raise_for_status()
        doc = r.json()
        if doc.get('stat') != 'ok' or int(doc.get('queryYear', 0)) != int(y):
            raise ValueError(f'unexpected TWSE holiday payload for {y}')
        out.update({d: desc for d, desc in doc['data']})
    return out


def holidays(refresh: bool = False, years=None) -> dict:
    """Reviewed snapshot, optionally refreshed from TWSE (official wins)."""
    snap = json.loads(HOLIDAYS.read_text()) if HOLIDAYS.exists() else {'holidays': {}}
    days = dict(snap.get('holidays', {}))
    if refresh:
        days.update(fetch_holidays(years or []))
    return days


def prices(directory: Path, key: str) -> pd.DataFrame:
    doc = json.loads((directory / (key + '.json')).read_text())
    chart, = doc['chart']['result']
    meta = chart['meta']
    if meta['symbol'] != SYMBOLS[key] or meta['dataGranularity'] != '1d':
        raise ValueError(f'wrong daily series for {key}')
    dates = pd.to_datetime(chart['timestamp'], unit='s', utc=True).tz_convert(
        meta['exchangeTimezoneName']).tz_localize(None).normalize()
    if not dates.is_unique or not dates.is_monotonic_increasing:
        raise ValueError(f'invalid dates for {key}')
    q = pd.DataFrame(chart['indicators']['quote'][0], index=dates)[['open', 'close']]
    adj = (chart['indicators'].get('adjclose') or [{}])[0].get('adjclose')
    q['adjclose'] = adj if adj is not None else q['close']
    q = q.astype(float)
    # A just-closed bar can carry close before adjclose; no corporate action that day.
    q['adjclose'] = q['adjclose'].fillna(q['close'])
    return q.where(q.gt(0) & np.isfinite(q)).dropna(subset=['close'])


# --- panel ------------------------------------------------------------------

def tw_sessions(quotes: dict, extra=()) -> pd.DatetimeIndex:
    """Actual sessions = dates with a TAIEX bar, plus pending future targets."""
    days = quotes['twii'].dropna(subset=['open', 'close']).index
    return days.union(pd.DatetimeIndex(list(extra))).sort_values()


def us_index(quotes: dict) -> pd.DatetimeIndex:
    days = quotes['sox'].index
    for k in US[1:]:
        days = days.intersection(quotes[k].index)
    return days


def panel(directory: Path, extra_targets=()) -> dict:
    quotes = {k: prices(directory, k) for k in SYMBOLS}
    sessions = tw_sessions(quotes, extra_targets)
    us_days = us_index(quotes)
    pos_u = us_days.searchsorted(sessions, side='left') - 1           # last US date < T
    prev = pd.Series(sessions, index=sessions).shift()               # S
    pos_u0 = us_days.searchsorted(pd.DatetimeIndex(prev.fillna(sessions[0])), side='left') - 1
    U = pd.Series(us_days[np.clip(pos_u, 0, None)], index=sessions).where(pos_u >= 0)
    U0 = pd.Series(us_days[np.clip(pos_u0, 0, None)], index=sessions).where((pos_u0 >= 0) & prev.notna().to_numpy())
    common = pd.DataFrame(index=sessions)
    common['S'] = prev
    common['U'] = U
    common['U0'] = U0
    for k in US:
        lc = np.log(quotes[k]['adjclose'].reindex(us_days))
        common[k] = lc.reindex(U).to_numpy() - lc.reindex(U0).to_numpy()
    # ADR premium: TSM ADR close at U vs 5 x 2330 close at S in USD.
    fx = quotes['usdtwd']['close']
    fx = fx.reindex(fx.index.union(us_days)).ffill(limit=3)
    tsm_close = quotes['tsm']['close'].reindex(us_days)
    tw_close = quotes['tsmc']['close']
    prem = (np.log(tsm_close.reindex(U).to_numpy() * fx.reindex(U).to_numpy())
            - np.log(ADR_RATIO * tw_close.reindex(prev).to_numpy()))
    prem = pd.Series(prem, index=sessions)
    common['adr_premium'] = prem
    common['adr_premium_dev'] = prem - prem.shift().rolling(PREMIUM_WINDOW, min_periods=PREMIUM_WINDOW).mean()
    outputs = {}
    for k in TARGETS:
        q = quotes[k].reindex(sessions)
        # Adjusted base: previous close on the target's basis (ex-dividend safe).
        ratio = (q['adjclose'] / q['close'])
        base = q['close'].shift() * ratio.shift() / ratio
        f = common.copy()
        # own_prev for T is S-1 -> S: the one-row diff at S, shifted onto T.
        f['own_prev'] = np.log(q['adjclose']).diff().shift(1)
        f['open_ret'] = q['open'] / base - 1
        f['close_ret'] = q['close'] / base - 1
        for h, move in (('opening', f['open_ret']), ('closing', f['close_ret'])):
            f[h] = move.gt(0).astype(float).where(move.notna() & move.abs().gt(1e-9))
        outputs[k] = f
    return outputs


# --- model ------------------------------------------------------------------

def fit(rows: pd.DataFrame, head: str, cols) -> dict:
    scaler = StandardScaler().fit(rows[cols])
    reg = LogisticRegression(C=1, max_iter=1000).fit(scaler.transform(rows[cols]), rows[head])
    return dict(features=list(cols), mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
                coef=reg.coef_[0].tolist(), intercept=float(reg.intercept_[0]), n=int(len(rows)))


def probabilities(model: dict, rows: pd.DataFrame) -> np.ndarray:
    x = rows[model['features']].to_numpy(dtype=float)
    return expit((x - model['mean']) / model['scale'] @ model['coef'] + model['intercept'])


def calibration(p: pd.Series, y: pd.Series, bins=(0, .3, .4, .5, .6, .7, 1.0001)) -> list:
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (p >= lo) & (p < hi)
        if m.sum():
            out.append({'bin': [lo, min(hi, 1.0)], 'n': int(m.sum()),
                        'mean_p': round(float(p[m].mean()), 4), 'observed_up': round(float(y[m].mean()), 4)})
    return out


def walk_forward(frame: pd.DataFrame, head: str, start='2016', end=None) -> pd.DataFrame:
    rows = frame.dropna(subset=[head, *FEATURES])
    if end is not None:
        rows = rows[rows.index <= pd.Timestamp(end)]
    parts = []
    period = rows.loc[start:]
    for quarter, test in period.groupby(period.index.to_period('Q')):
        past = rows[rows.index < quarter.start_time]
        if len(past) < 500 or past[head].nunique() < 2:
            continue
        parts.append(pd.DataFrame({
            'observed_up': test[head], 'base_rate': past[head].mean(),
            'tsm_only': probabilities(fit(past, head, BASELINE), test),
            'model': probabilities(fit(past, head, FEATURES), test)}, index=test.index))
    return pd.concat(parts)


def summarize(scores: pd.DataFrame) -> dict:
    y = scores.observed_up
    brier = {c: round(float((scores[c] - y).pow(2).mean()), 5) for c in ('base_rate', 'tsm_only', 'model')}
    up = scores.model >= .5
    gains = ((scores.base_rate - y) ** 2 - (scores.model - y) ** 2).to_numpy()
    c = gains - gains.mean()
    var = c @ c + sum(2 * (1 - lag / 11) * (c[lag:] @ c[:-lag]) for lag in range(1, 11))
    se = float(np.sqrt(max(var, 0)) / len(gains))
    years = {}
    for yr, g in scores.groupby(scores.index.year):
        years[str(yr)] = {'n': int(len(g)), 'hit': round(float(((g.model >= .5) == g.observed_up).mean()), 4),
                          'base_up': round(float(g.observed_up.mean()), 4)}
    conf = scores[(scores.model - .5).abs() >= .15]
    return dict(n=int(len(scores)), start=str(scores.index.min().date()), end=str(scores.index.max().date()),
                base_rate=round(float(y.mean()), 4), brier=brier,
                skill_vs_base=round(1 - brier['model'] / brier['base_rate'], 4),
                brier_gain_ci95=[round(float(gains.mean() - 1.96 * se), 5), round(float(gains.mean() + 1.96 * se), 5)],
                hit=round(float((up == y).mean()), 4), hit_always_up=round(float(max(y.mean(), 1 - y.mean())), 4),
                recall_up=round(float(up[y == 1].mean()), 4), recall_down=round(float((~up[y == 0]).mean()), 4),
                confident={'n': int(len(conf)), 'share': round(len(conf) / len(scores), 4),
                           'hit': round(float(((conf.model >= .5) == conf.observed_up).mean()), 4) if len(conf) else None},
                calibration=calibration(scores.model, y), by_year=years)


def train(directory: Path, through: str) -> tuple[dict, pd.DataFrame]:
    through_ts = pd.Timestamp(through)
    frames = panel(directory)
    models, reports, preds = {}, {}, []
    for k in TARGETS:
        frame = frames[k]
        if through_ts not in frame.index:
            raise ValueError(f'{through} is not a TWSE session in the data')
        models[k], reports[k] = {}, {}
        for h in HEADS:
            scores = walk_forward(frame, h, end=through)
            reports[k][h] = summarize(scores)
            rows = frame.dropna(subset=[h, *FEATURES])
            rows = rows[rows.index <= through_ts]
            models[k][h] = fit(rows, h, FEATURES)
            preds.append(scores.assign(target=k, head=h))
    artifact = dict(schema=SCHEMA, trained_through=through, created_at=pd.Timestamp.now(tz='UTC').isoformat(),
                    features=FEATURES, baseline=BASELINE, symbols=SYMBOLS, adr_ratio=ADR_RATIO,
                    premium_window=PREMIUM_WINDOW, models=models, validation=reports,
                    source_hashes={k: hashlib.sha256((directory / (k + '.json')).read_bytes()).hexdigest()
                                   for k in SYMBOLS})
    artifact['model_id'] = digest(artifact)
    return artifact, pd.concat(preds)


def check_model(model: dict) -> None:
    if model.get('schema') != SCHEMA or model.get('model_id') != digest(model):
        raise ValueError('invalid frozen model')


def infer(model: dict, directory: Path, target: pd.Timestamp, as_of: pd.Timestamp, replay: bool) -> dict:
    """Probabilities for one target session. Raises when inputs are incomplete."""
    check_model(model)
    if target <= pd.Timestamp(model['trained_through']):
        raise ValueError('target is inside the training window')
    frames = panel(directory, extra_targets=[target])
    results = {}
    for k in TARGETS:
        row = frames[k].loc[[target]]
        if row[FEATURES].isna().any().any():
            results[k] = {'status': 'unavailable',
                          'missing': [f for f in FEATURES if pd.isna(row[f].iloc[0])]}
            continue
        results[k] = {'status': 'available',
                      'inputs': {f: round(float(row[f].iloc[0]), 6) for f in FEATURES}}
        for h in HEADS:
            p = float(probabilities(model['models'][k][h], row)[0])
            results[k][h] = {'up': round(p, 6), 'down': round(1 - p, 6)}
    r = frames['twii'].loc[target]
    return dict(schema=SCHEMA, status='retrospective_replay' if replay else 'research_preopen_forecast',
                model_id=model['model_id'], target_date=str(target.date()), as_of=as_of.isoformat(),
                tw_source_date=str(pd.Timestamp(r['S']).date()) if pd.notna(r['S']) else None,
                us_source_date=str(pd.Timestamp(r['U']).date()) if pd.notna(r['U']) else None,
                us_base_date=str(pd.Timestamp(r['U0']).date()) if pd.notna(r['U0']) else None,
                adr_premium=None if pd.isna(r['adr_premium']) else round(float(r['adr_premium']), 6),
                results=results)


def save_new(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent) as temp:
        staged = Path(temp) / 'output.json'
        staged.write_text(json.dumps(data, indent=1, allow_nan=False) + '\n')
        os.link(staged, path)   # never overwrite a frozen artifact


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('command', choices=['train'])
    p.add_argument('--through', required=True, help='last TWSE session in the training window')
    p.add_argument('--prices', type=Path, help='Yahoo chart JSON folder (default: download now)')
    p.add_argument('--model', type=Path, default=MODEL)
    p.add_argument('--scores', type=Path, help='optional CSV of walk-forward predictions')
    a = p.parse_args()
    if a.model.exists():
        p.error('model path exists; a new model needs a new path')
    with TemporaryDirectory() as tmp:
        directory = a.prices or Path(tmp)
        if not a.prices:
            fetch(directory)
        model, scores = train(directory, a.through)
    if a.scores:
        scores.to_csv(a.scores, index_label='date', mode='x')
    save_new(a.model, model)
    print(json.dumps({k: {h: {x: model['validation'][k][h][x] for x in ('n', 'hit', 'hit_always_up', 'brier', 'skill_vs_base')}
                          for h in HEADS} for k in TARGETS}, indent=1))


if __name__ == '__main__':
    main()
