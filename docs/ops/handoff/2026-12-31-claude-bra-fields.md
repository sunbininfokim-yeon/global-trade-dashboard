# 브라질 유·가스전 (2026-12-31)

브랜치 `claude/bra-fields`. 병합 순서는 #1643 → #1645 → #1649 → 이 PR.

- 대조 결과는 `scripts/resource_monitor/review/br_anp_diff.md`, 자료는 `public/data/br_fields_anp.json`, 생성 코드는 `br_anp.py`.
- Global Energy Monitor의 2024년 생산량은 144개가 ANP와 다르고, 그중 141개는 똑같이 5.17% 크다. 화면은 ANP 값을 앞세우고 이유를 적는다.
- Agulhinha는 옆 유전 안에 찍혀 있어 ANP 등록 경계 안으로 옮겼다(`site_fixes.py`).

## 확인하지 못한 것

- 매장량과 발견 연도. ANP 공개 파일에 유전별 값이 없다.
- 비전통형 29곳의 분류. ANP는 전통형과 비전통형을 나누지 않는다.
- Budião Sudeste, Bumerangue, Cavala, Iracema, Júpiter, Lapa Sudoeste, Naru, Norte de Sururu, P-84, Pão de Açúcar, Sagitário. ANP 유전 목록에 이 이름이 없다.
- Canapu는 등록 경계에서 2.7 km 벗어나 있다. 다른 유전 안은 아니어서 옮기지 않았다.
