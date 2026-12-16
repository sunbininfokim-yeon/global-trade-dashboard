# 2026-12-16 자원 모니터 데이터 인수인계

브랜치 `codex/resource-monitor-data` · 기준 main `e5c10790f` · 설계 [#1406](https://github.com/sunbininfokim-yeon/global-trade-dashboard/pull/1406).
설계 브랜치의 문서를 읽고 최신 main에서 독립적으로 시작했다. UI, 워커, 배포 설정, 프로젝트 DB는 변경하지 않았다.

## 원본과 재현

- GEM 공식 엑셀 4종을 새로 수집하고 파일별 CC BY 4.0을 확인했다. [SOURCES.md](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)에 인용문, 권장 표기, 릴리스, 필드 목록, 수집 기록을 남겼다. 다운로드 신청 정보·임시 서명·원본은 커밋에서 제외했다.
- [실행 및 연동 안내](../../../New%20for%20anti/scripts/resource_monitor/README.md)에 입력, 갱신, 상태 정의와 경계 기준을 기록했다. 릴리스 확인과 승인된 파일의 수집·정규화·검증은 명령으로 실행한다. 다음 릴리스의 양식 신청과 라이선스 검토는 별도다.
- 검토용 빌드·원본 재생성 대조·테스트 10개 통과. 182개 국가·지역 키, 141개 샤드, 16,860개 시설, 29,568개 지표. crosswalk 누락 0, 출처 없는 지표 0.
- 사우디 주 국가 44개 중 GOGET 29개, 철광석 1개, 제철소 14개다. GOGET 운영사 Saudi Arabian Oil 29개. 원유 23개와 가스 17개 중 11개가 겹친다. 석탄광은 이 파일에 사우디 행이 없다.

## Claude가 연결할 때

세계 화면은 index.json에서 품목별 status와 count를 사용한다. 두 에너지 품목 동시 선택은 oil.field_count를 쓴다. 국가 화면은 ok 품목이 있는 국가만 countries/ISO3.json 배열을 받는다. 출처 표기는 manifest.json의 citation과 라이선스·가공 내역을 함께 표시한다. 지표는 원본 정의·연도·단위를 병기한다.

| 파일 | 바이트 |
|---|---:|
| index.json | 41,358 |
| USA.json | 2,796,406 |
| CHN.json | 2,368,572 |
| CAN.json | 995,401 |
| IND.json | 719,791 |
| RUS.json | 480,448 |

**미완료 — 좌표 불일치 202건은 사람의 검토가 필요하다.** 일반 빌드와 검증의 실패를 확인했다. 검토 전 병합·배포하지 않는다.
지도에 표시 가능한 점은 ok 14,057건, near_border 112건(15km), offshore_ok 1,865건이다. 좌표 누락·비정상 624건과 mismatch 202건은 목록으로만 표시한다. 좌표를 보정하지 않았다.
[감사 파일](../../../New%20for%20anti/public/data/resource_monitor/audit/geo_check_report.json)과 PR 표에서 타국 내부 44건, 해상 최근접국 차이 116건, 허용 거리 초과 32건, 지도 피처 누락으로 분류한 10건을 대조할 수 있다.

국가 요약은 P3로 남겼다. 구리·니켈·리튬·코발트는 manifest의 license_pending 상태만 제공한다. 정기 실행 워크플로는 만들지 않았다.
