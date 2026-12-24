# 자원 모니터 시설 파일 나누기 (미국·중국)

브랜치 `claude/resource-shard-split`. 병합·배포하지 않았다.

## 바뀐 것

- `countries/USA.json` 4.62MB → 2.09MB, `countries/CHN.json` 4.30MB → 1.42MB. 소유주·출처·상세와 과거 지표는 `facility_details/<ISO3>/00~15.json`(가장 큰 것 221KB)으로 옮겼다. 시설을 열 때 한 조각만 읽는다.
- `scripts/resource_monitor/shards.py`가 나누기와 합치기를 맡는다. `build.py`, `cis_draft.py`, `gem_draft.py`, `validate.py`와 테스트는 합친 전체 기록으로 작업한다.
- 목록 파일 상한을 5MB에서 3MB로 낮췄다. 넘는 국가는 `shards.SPLIT`에 추가한다.
- 조각을 읽지 못하면 "불러오지 못했습니다"와 다시 시도 버튼을 보인다. 목록용 기록을 값이 없는 것처럼 표시하지 않는다.

## 확인

- 합친 미국 4,366개, 중국 4,005개 기록이 나누기 전과 값이 같다. manifest를 뺀 다른 파일은 바이트까지 같다.
- 모든 시설을 열어 main 화면과 HTML을 대조했다. 미국 4,402개, 중국 4,041개(품목·탭 화면 36개씩 포함) 모두 같다.
- 전 국가 화면 점검 7,264회에서 새 오류가 없다.

## 남은 것

- `gem_draft.py`는 GEM 통합문서 6개(sha256 일치)로 끝까지 돌려 차이 0건을 확인했다. `build.py`·`cis_draft.py`는 일부 공개 원본(GA, IEA, Wikidata 등)이 없어 원본 재처리를 돌리지 못했고, 저장 단계가 현재 파일과 같은 바이트를 만드는지만 시험했다. 원본이 있는 곳에서 `validate.py --draft --cache DIR`로 확인한다.
- 미국·중국 시설 파일을 고치는 다른 브랜치가 있으면 main을 합친 뒤 `shards.load()`와 `shards.split()`으로 다시 써야 한다.
