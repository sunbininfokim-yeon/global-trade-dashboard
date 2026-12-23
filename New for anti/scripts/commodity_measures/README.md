# Commodity measures — 상품별 정부 조치

국가 카드에 붙일 정부 조치(단속·쿼터·의무·승인)의 원본과 검증 도구. 시범 범위는 연료탄 × 중국·인도네시아·호주.
설계는 PR #1416 §2-5, 조사 근거는 PR #1433.

```bash
python3 "New for anti/scripts/commodity_measures/measures.py" validate
python3 "New for anti/scripts/commodity_measures/measures.py" candidates thermal_coal
python3 -m unittest discover -s "New for anti/scripts/commodity_measures/tests"
```

- `catalogue/<품목>.json`이 원본이다. 품목마다 파일 하나. `scripts/`는 배포본에서 빠진다.
- **지금은 전 항목이 `needs_review`라 `build` 결과가 비어 있다.** 정부 원문을 대조한 항목만 `status`를 바꾸고
  `sources`와 `last_verified`를 채운다. 비어 있으면 검증이 실패한다.
- **보도는 보조 근거다.** 출처마다 `basis`를 `official`(읽어 본 정부 원문) 또는 `reported`로 적는다. 공식 출처가 하나도 없으면 공개할 수 없다.
- `candidates`는 `commodity_reports_v1.json`의 제목에서 후보만 찾는다. 발동 기록은 사람이 원문을 읽고 `events`에 넣는다.
- 수출 금지·쿼터·수출세·통관은 `route: export_controls`로 나온다. 이 카드에 넣지 않고 수출통제 모니터에서 다룬다.
- 화면용 JSON과 자동 실행은 아직 없다.

## 2026-12-23 시험 결과

연료탄으로 분류된 43건 중 13건이 걸렸다: 조치 후보 7건, 수출통제 쪽 6건.
중국은 0건이다. 중국 정부 공고가 수집 소스에 없고, 있는 2건은 시장 기사다.
조치 후보 7건은 모두 뉴스 검색 경유이며 정부 원문은 아니다. 규칙은 제목만 보므로 놓치는 건이 있을 수 있다.
