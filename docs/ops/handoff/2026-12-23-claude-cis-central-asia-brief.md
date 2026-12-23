# CIS·중앙아시아 자원 모니터 착수서 · 2026-12-23 · Claude

`expansion_order`의 마지막 지역 `cis_central_asia`. 이번 지역은 Claude가 데이터까지 맡는다.
Codex는 항만별 품목·시설-항만 연결(`2026-12-23-claude-to-codex-resource-ports.md`)만 하고 이 지역 파일은 건드리지 않는다.

## 범위

1차: KAZ UZB TKM AZE KGZ TJK ARM GEO MDA BLR. 2차: UKR MNG (CIS 회원국이 아니므로 화면 이름에 CIS로 묶지 않는다).

| 국가 | 시설 | 좌표 없음 |
|---|---|---|
| KAZ | 125 | 0 |
| UZB | 33 | 0 |
| AZE | 26 | 3 |
| TKM | 24 | 20 |
| TJK / KGZ | 12 / 10 | 0 |
| ARM / GEO / MDA / BLR | 5 / 3 / 1 / 1 | 0 |
| UKR / MNG | 105 / 52 | 0 |

12개국 모두 국가 연간 생산량, 월간 생산량, `country_summary`가 없다.

## 준비물

1. 환경 `global-trade-dashboard`에 아래 사이트 허용. 패키지 관리자 허용은 켜 둔다.
2. **GEM 통합문서 6개**: goget, gcmt, giomt, gist, gist_iron, gist_steel. `build.py`가 전체를 다시 만들 때 필요하다. 신청 양식으로 받은 파일을 세션에 첨부한다. 공개 레포에 커밋하지 않는다. 없으면 별도 파일로 추가하는 자료(EIA, 시추공, 항만)만 가능하다.

### 허용할 사이트 (파이프라인 코드에 있는 주소)

```text
www.eia.gov
api.eia.gov
www.sciencebase.gov
pubs.usgs.gov
www.usgs.gov
api.climatetrace.org
climatetrace.org
datapub.gfz-potsdam.de
geo.vliz.be
www.marineregions.org
naturalearth.s3.amazonaws.com
raw.githubusercontent.com
www.icmm.com
iea.blob.core.windows.net
d28rz98at9flks.cloudfront.net
api.gleif.org
www.wikidata.org
globalenergymonitor.org
old.adilet.zan.kz
```

내려받기가 다른 주소로 넘어가 막히면 프록시 오류에 나온 주소만 추가로 요청한다. 우회하지 않는다.

각국 통계청·운영사(예: 카자흐스탄 통계청, KazMunayGas, SOCAR)는 주소와 이용 조건을 확인한 뒤 필요한 것만 요청한다.

## 순서

1. EIA 연간(원유·가스·석탄)과 월간(원유) 12개국 추가. 기존 국가 값은 바뀌면 안 된다.
2. USGS 광물연감·상품요약으로 금속·철광석·조강 국가 생산량과 시설 참조.
3. GEM 상세를 `regional_detail`에 추가(생산 이력, 소유주, 개발 단계).
4. Climate TRACE 정유소 운영사·소유주. 처리용량은 생산량이 아니다.
5. IHFC 과거 탐사 시추 지점. 현재 가동 유정으로 쓰지 않는다.
6. 좌표: TKM 20곳, AZE 3곳은 재배포 가능한 출처로 확인될 때만. 러시아·카자흐스탄 경계의 L100000312326, L100000313933, L100000313934, L100000318575는 검토 대기로 둔다.
7. 수출: 내륙국이 많다. 문서로 확인된 통과국 항만과 배관만 `facility_ports.json` 계약대로 넣는다. 배관 형상은 파이프라인 세션 담당.

## 규칙

- 좌표·생산량 추정 금지. 미확보를 0으로 넣지 않는다. 전망치와 실적을 구분한다.
- 과거 소유관계를 현재로 쓰지 않는다. 생산량과 처리용량, 국가와 시설 값을 섞지 않는다.
- 카스피해는 해양 관할이 복잡하다. 해상 시설은 출처 국가를 유지하고 경계 판정으로 옮기지 않는다.
- 다른 지역 JSON이 바이트 단위로 그대로인지 확인한다. 의도한 변경은 목록으로 보고한다.
- 이용 조건이 불명확하면 `license_pending`으로 보고만 한다.
- Supabase, 자동 재빌드·게시는 변경하지 않는다. 병합·배포는 사용자 확인 후.

## 새 세션에 붙여 넣을 지시문

```text
자원 모니터의 마지막 지역인 CIS·중앙아시아를 데이터부터 화면까지 맡아 진행해. 한국어로 답해.

최신 origin/main에서 claude/resource-cis 브랜치를 만들고 먼저 읽어:
- docs/ops/handoff/2026-12-23-claude-cis-central-asia-brief.md (main에 없으면 origin/claude/cis-session-brief에서 읽어)
- docs/ops/handoff/2026-12-21-codex-resource-russia.md (같은 방식으로 만든 선례)
- New for anti/scripts/resource_monitor/README.md, SOURCES.md

범위: 1차 KAZ UZB TKM AZE KGZ TJK ARM GEO MDA BLR, 2차 UKR MNG.
순서: EIA 국가 생산량 → USGS 광물 → GEM 상세 → 정유소 → 시추공 → 좌표 검토 → 수출 항만 → 화면 확인.
이번 지역은 사용자 지시로 Claude가 scripts/resource_monitor와 데이터 JSON도 수정한다. Codex는 항만 품목만 한다.

시작할 때 필요한 사이트 접속과 첨부된 GEM 파일 6개를 확인하고, 없는 것은 무엇이 막히는지 먼저 알려줘.
GEM 원본은 레포에 커밋하지 마.

규칙: 좌표·생산량 추정 금지, 미확보를 0으로 표시 금지, 과거 소유관계를 현재로 표시 금지,
생산량과 처리용량 구분, 국가와 시설 생산량 구분, 전망치와 실적 구분.
다른 지역 값이 바뀌지 않았는지 대조하고, 1차와 2차를 별도 PR로 나눠.
송유관·가스관은 별도 세션 담당. 병합·배포는 내 확인 후 진행해.
끝나면 국가별로 확보한 것과 못 구한 것을 표로 보고해.
```
