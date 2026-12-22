# 중남미 리튬·희토류 생산량과 정유소 지분 · Claude 인계

[직전 작업](2026-12-22-codex-resource-latam-primary.md) 커밋 `371ca488f`에 이어 `codex/resource-latam-locations`에서 작업했다. 화면과 배포 설정에는 변경이 없다.

## 화면에 연결할 데이터

`public/data/resource_monitor/manifest.json`의 `latin_primary`가 가리키는 파일에 네 항목을 추가했다. 출처는 `manifest.sources[source_key]`에서 확인한다. 기존 BRA, CHL, ECU 자료와 국가별 지도 점은 그대로다.

| 항목 | 표시 기준 |
|---|---|
| `lithium.annual.projects` | 아르헨티나 페닉스, 살라르 데 올라로스, 카우차리올라로스의 2022·2023년 탄산리튬환산량(t LCE)이다. 카우차리올라로스 2022년 원문의 대시는 미상이다. 페닉스는 프로젝트 이름으로만 표시한다. |
| `lithium.issuer_quarterly.periods` | 카우차리올라로스의 프로젝트 전체 탄산리튬 생산량이다. 2025년 1분기부터 2026년 3분기까지 7개 분기다. 최근 3개 분기는 9,660톤, 9,280톤, 9,550톤이다. |
| `lithium.quarterly.periods` | 아르헨티나 정부가 발표한 두 분기다. 2025년 3분기는 정부 8,300톤, 기업 8,332톤으로 출처를 병기한다. 기간과 단위가 다른 연간 LCE와 구분한다. |
| `rare_earths.years` | 브라질 세라베르데의 Pela Ema 광산에서 생산한 혼합 탄산염에 포함된 총희토류산화물(TREO)은 2024년 150톤, 2025년 40톤이다. 시설 ID는 미확인이다. 인근 가공공장 BRA0288의 생산량으로 표시하지 않는다. |

## 정유소 상세 화면

1. `refinery_equity.sites`는 Climate TRACE에서 확인한 20개국·지역 정유소 61곳의 근거 행을 담고 있다. 201행 중 182행은 소유 경로 말단의 지분이 미상이고 나머지 19행은 경로가 없다. `not_disclosed`는 해당 출처의 상태다. 0%로 표시하지 않는다.
2. `refinery_equity.issuer_disclosures`를 같은 시설 ID로 추가 조회한다. YPF 2025년 연차보고서는 라플라타, 루한데쿠요, 플라사우잉쿨 세 곳을 전액 소유로 명시했다. 원문의 정성적 표현에 맞춰 ‘YPF 전액 소유’로 표시한다. 이 문구에 별도 숫자가 없어 `share_pct`는 null이다. 나머지 58곳은 직접 지분 미확인이다.
3. `corporate_history`는 법인 이력 전용이다. 캄포두란(ct:3143728)의 Refinor S.A.는 2023년 두 주주가 각각 50%를 보유했고, 2025-10-28부터 YPF가 법인 주식 100%를 보유했다고 공시했다. 마나우스(ct:712279)는 2022년 법인 인수 심사 자료다. 어느 것도 정유소 직접 지분으로 복사하지 않는다.

## 재현과 갱신

[출처 목록](../../../New%20for%20anti/scripts/resource_monitor/SOURCES.md)과 [재빌드 절차](../../../New%20for%20anti/scripts/resource_monitor/README.md)를 참조한다. 기존 월간 점검 경로에 정부 PDF 6개와 Climate TRACE CSV를 등록했다. 원본 개정 시 검토가 필요하다. 새 PDF 발간과 SEC 공시 4건은 수동으로 확인한다. SEC 원문은 웹에서 열람했으며 자동 다운로드는 HTTP 403이었다. 로컬 커밋을 반영하기 전까지 운영 점검에는 적용되지 않는다.

오프라인 재빌드와 독립 검증에서 국가 매칭 누락은 0건이다. 정적 산출물은 latin_primary.json(190,308바이트)과 manifest.json만 바뀌었다. 자원 모니터 테스트 114건과 월간 점검 테스트 4건이 통과했다. Climate TRACE 공개 내보내기를 다시 실행해 CSV 해시가 일치함을 확인했다.
