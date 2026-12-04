# US→KR L3 pipeline — 2026-12-04

Headline: `high:downside`
Tier B edges fired: 4
Sources: cboe_vol_indices, finra_short, yahoo_spot_options_fallback

## Channels
- downside: high heat=10.641 kr=['000660', '005930']
- upside: high heat=5.1518 kr=['000660', '005930']
- vol_up: quiet heat=0.0 kr=[]
- vol_down: quiet heat=0.0 kr=[]

## Hit-rate (overnight open, any driver ≤−2%)
- alert days: 101 / 249
- frac_neg alert=0.7327 vs baseline=0.4779 (lift=0.2548)
- mean alert R=-0.021277 baseline=0.005463

## Recalibration suggestions
- downside_hit_rate_mean=0.8201
- keep_downside_emphasis=True

## Regime-proxy backtest (downside overnight)
- n=286 mean=-0.030238 frac_neg=0.8252

Tier A 고정 링크 (+ Tier B corr 발견, 하향 가중). 주체 특정 없음. 하방=실제 발화한 풋 우위/갭 스트레스×KR 링크 heat. IV 변화가 없으면 거래량만으로 vol-long/vol-short를 판정하지 않음. open30m_prior는 수익률 버킷 프록시(옵션 히스토리 아님).
