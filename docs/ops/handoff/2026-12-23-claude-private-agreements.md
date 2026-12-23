# 기업 간 협약과 탈퇴 기업 (2026-12-23, Claude)

- 자료: `New for anti/scripts/commodity_measures/agreements.json` (협약 6건). 출력은 `commodity_measures_v1.json`의 `agreements`, `agreement_news`.
- 화면: 생산 조절 카드 아래 "기업 간 협약 · 탈퇴 기업". 정부 조치와 섞지 않는다.
- 자동 탐지: 협약 이름과 탈퇴 표현이 함께 나온 기사만 보조로 붙인다. 뉴스 소스 `gn_commodity_pacts` 추가.
- 수입 규제: 화면에 이미 있는 "품목별 규제"와 겹쳐서 링크를 따로 넣지 않았다. 품목 태그가 빠져 안 보이던
  `trade_scope.json` 행만 고쳤다 (철강 i15·i16·i29, 일반탄 i18·i21·i23, 바이오매스 i11).

## 남은 일

- 전부 검색으로 찾은 보도·보고서이고 원문을 직접 열지 못했다. 원문 확인 후 `basis`를 올린다.
- 아마지·글렌코어·포드의 탈퇴 날짜 미확인. 참여 기업은 전체 명단이 아니다.
- 석유·가스(OGDC)는 탈퇴 기업을 찾지 못해 넣지 않았다.
