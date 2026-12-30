# 정부 공고 소스 — 자동 수집 후보

조사일 2026-12-23. 이 세션에서는 해당 사이트에 접속하지 못했다. **RSS 유무, 자동 요청 응답, 이용 조건은 전부 미확인**이다.
"수집 중"은 main의 `commodity_reports_v1.json` `feed_status`에서 성공을 확인한 것이다.

| 국가 | 기관 | 용도 | 현재 상태 | 다음 확인 |
|---|---|---|---|---|
| CHN | 국가에너지국 nea.gov.cn | 查超产, 保供, 비축 능력 | 미등록 | 목록 페이지, 응답 코드, 재이용 조건 |
| CHN | 국가광산안전감찰국 chinamine-safety.gov.cn | 안전감찰, 집행 사례 | 미등록 | `/zfxxgk/fdzdgknr/tzgg/` 목록 |
| CHN | 국가발전개혁위 ndrc.gov.cn | 공동 통지, 회의 | 미등록 | 석탄 키워드 필터 필요 |
| IDN | 에너지광물자원부 esdm.go.id | RKAB, DMO, HBA | **수집 중** (`id_esdm`) | 제목 키워드로 조치 후보 추출 |
| IDN | 무역부 kemendag.go.id | 수출 규정 (모니터 몫) | **수집 중** (`id_kemendag`) | — |
| IDN | ESDM 법령정보 jdih.esdm.go.id | 결정문 원문 | 미등록 | 신규 결정 목록 유무 |
| AUS | DCCEEW, Clean Energy Regulator | Safeguard | 미등록 | 뉴스 RSS 유무 |
| AUS | EPBC 공개 포털 | 광산 승인 | 미등록 | 조회 방식 |
| AUS | NSW 독립계획위원회, QLD 정부 보도자료 | 주 승인, 로열티 | 미등록 | RSS 유무 |
| AUS | 공정노동위원회 fwc.gov.au | 파업 명령 (공급 변수) | 미등록 | 석탄 필터 가능 여부 |

접근 제한이 있으면 우회하지 않고 수기 갱신 + 확인일 표시로 간다.
**제안:** 인도네시아는 기존 수집분으로 후보 추출을 먼저 시험하고, 중국·호주는 접속 확인 뒤 정한다.
