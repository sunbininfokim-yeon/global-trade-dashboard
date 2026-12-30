# 수출통제 주간 점검

수출통제 모니터(원자재 › 모니터링)와 무역 지도는 `New for anti/public/data/export_controls/` 를 읽는다. 이 디렉터리는 그 카탈로그를 매주 검사하고, 검사했다는 기록을 GitHub PR로 남기는 쪽이다. 워크플로 파일 설치와 화면 별칭은 Claude가 한다.

## 카탈로그 구조 (2026-10-02부터)

하나의 JSON이 아니라 `manifest.json` + 분류별 모듈이다.

- `manifest.json` — `as_of`, `levels`, `measure_types`, `modules`(분류 → 파일), `survey`
- `agri.json`, `energy.json`, `minerals.json` — 각자 `category` 와 그 분류의 `controls` 만

행은 `category` 와 같은 모듈 파일에 둔다 (`validate` 가 잡는다). 새 분류(예: 귀금속)는 파일 하나와 `modules` 한 줄이면 되고, 검증기는 manifest 의 분류를 그대로 쓴다. 행에는 화면 표시용 `country_ko` 를 넣는다. 읽기는 `export_controls/catalogue.py` 의 `load()` 하나로 통일했다.

매니페스트의 `trade_scope_file`은 품목별 공급국·수입시장, 관할별 수입 조치와 광물 가공조건을 제공한다. 시장의 국가 목록은 USDA·FAO, USGS·IEA, Energy Institute 등 품목별 출처로 추적할 수 있다. 수입 조치에는 원산지·공급망, 품목 적용 기준, 날짜·예외를 적는다. 가공조건은 원광·정광과 제련·정련·화학 가공품의 취급을 따로 적고, 기존 수출 행이 있으면 `export_control_id`로 연결한다. 이 자료는 수출 통제 지도 색과 주간 수출 카탈로그 집계에 포함되지 않는다.

가공조건·생산 규제의 `commodities`는 수출 카탈로그와 같은 품목 식별자를 사용한다. 광물 가공조건의 `products`에는 제품 형태, 가공 단계, 확인된 HS, 품위 및 수출 기준을 적는다. 수출통제 모니터의 품목 필터와 주간 결과표에서 이 자료를 확인할 수 있다.

## 공식과 보조 (2026-12-23 사용자 지시)

행의 본문(`measure_ko`, `source`, `url`, `basis: official`)은 읽어 본 정부 원문으로만 쓴다.
보도나 검색 발췌로만 확인한 새 변경은 본문을 고치지 않고 `pending_update`에 넣는다. 화면에는 본문 아래
「보조 · 원문 확인 전」으로 나온다. 원문을 읽으면 본문·출처·`verified_at`을 갱신하고 `pending_update`를 지운다.

## 주기

매주 월요일 02:00 UTC. 격주가 아니다. 인도 설탕은 9월 30일에 기한이 끝나고, 러시아 석유제품 금지의 예외도 월 경계에서 움직이며, 팜유 기준가는 달 안에서 바뀐다. 조치가 그대로인 주도 그 주 기록은 남긴다. 카탈로그는 원문을 읽은 뒤에만 고친다.

## 나라 목록

처음에는 카테고리마다 30개국이었다. 2023–2024년 1차 수출이 큰 나라다. 농산물은 USDA PSD·FAO, 귀금속·광물은 USGS, 에너지는 IEA. 재수출 허브(네덜란드, 벨기에, 싱가포르, 스위스, 홍콩)는 빼다. 아랍에미리트는 원유 수출국이라 에너지에만 있다.

2026-10-14에 반도체 원료와 빠져 있던 1차 수출국을 더했다. 농산물은 모로코(인광석), 이스라엘·요르단·벨라루스(염화칼륨), 에티오피아(커피), 카메룬(코코아). 광물은 르완다(탄탈럼), 모잠비크(티타늄·흑연), 노르웨이(금속규소), 독일(폴리실리콘), 일본(티타늄·인듐), 베트남(텅스텐·희토·규사), 앙골라(석영), 가봉(망간), 타지키스탄(안티모니), 튀르키예(붕소·크로뮴), 우즈베키스탄(금). 에너지는 니제르·우즈베키스탄(우라늄). 호주 에너지 목록에는 우라늄을 붙였다.

이집트(쌀·밀), 미얀마(쌀), 가나(코코아), 벨기에(다이아몬드), 싱가포르(석유제품)는 그 품목의 생산 상위가 아니거나 다른 그룹에만 있어서 `pinned_outside_role`로 같이 본다.

대시보드에 없는 품목도 슬러그는 둔다. 금, 은, 백금, 팔라듐, 다이아몬드, 석유제품, 우라늄, 면화, 쇠고기, 과일. 수출통제 모니터는 슬러그와 상관없이 모든 행을 보여 준다. 품목별 무역 지도에 색이 칠해지려면 Claude가 `export-controls.js`의 `ALIASES`에 슬러그를 넣어야 하고, 한글 이름은 같은 파일의 `COMMODITY_KO`에 있다.

목록 원본은 `universe.py`다. `universe.json`은 그 출력이다.

## 실행

저장소 루트에서:

```bash
cd "New for anti/scripts"
python3 -m export_controls.universe    # universe.json 재생성
python3 -m export_controls.validate
python3 -m export_controls.survey
python3 -m unittest export_controls.tests.test_controls
```

`survey.py`는 검증이 실패하면 주를 기록하지 않는다. 성공하면 `surveys/weeks.json`에 그 ISO 주 한 칸을 넣거나 같은 주를 덮어쓴다. `unchecked`는 원문을 아직 안 본 나라·품목이다. 통제가 없다는 뜻이 아니다.

## Claude가 설치할 것

`workflow.yml.example`을 `.github/workflows/export_controls_weekly.yml`로 복사한다. `cursor/` 브랜치는 그 경로를 수정할 수 없다. 잡은 main에 push하지 않고 `cursor/export-controls-weekly-survey` PR 하나를 갱신한다.

이번 카탈로그에서 화면 별칭이 필요한 슬러그: `petroleum_products`, `fruit`, 그리고 아직 행이 없는 귀금속 슬러그(`gold`, `silver`, `platinum`, `palladium`, `diamonds`).

## 주간 결과표 (2026-10-02부터)

`survey.py`가 `report.py`로 그 주의 결과표를 `surveys/reports/<주>.md`(와 `latest.md`)에 쓰고,
주간 PR 본문에 이 표가 들어간다.

1. **기한**: 살아 있는 행의 `until`·`review_valid_until`이 지났거나 21일 안에 오는 것.
   지난 `until`은 화면에서 「기한 경과」로 보인다.
2. **원문 링크**: 수출·수입·가공조건·생산 규제 행의 대표 링크를 확인한다. 같은 URL은 한 번 요청한다. 404·410만 「깨짐」이고, 차단·시간 초과·5xx는
   「자동 확인 불가」다(정부·언론 사이트는 봇을 자주 막는다).
3. **공고 → 후보**: 보고서 파이프라인의 `boards.export_controls` 중 최근 8일의
   수출금지·수출통제·해제·목록조정 공고를 발표국·품목으로 카탈로그 행과 맞춘다.
   맞으면 「갱신 후보」, 아니면 「신규 후보」와 초안(신뢰도 low, 재확인 필요). 원자재를
   명시하지 않은 기술 통제(반도체·무기 등)는 건수만 적는다.
4. **열린 질문**과 감시 쌍 커버리지.
5. **수입통제·광물 가공조건·생산 규제**의 시행·종료·재검토 날짜. 연결된 수출 행에서 가공조건 날짜를 가져올 수 있다. 생산 규제의 날짜는 생산 행에 기록한다. 시행 예정일이 지나면 원문 확인이 필요하다. 생산 규제 표에는 승인 범위·단위와 확정 여부, 후속 확인 항목을 적는다.
6. **우선 후속 확인**은 `open_questions.json`의 근거와 확인일을 표시한다. 날짜가 공고되지 않은 건도 추적한다. 원문에서 연장·재개를 확인한 뒤 해당 항목을 갱신한다.

표는 카탈로그를 고치지 않는다. 초안은 원문을 읽고 분류 모듈 파일에 직접 넣는다.
로컬에서 네트워크 없이 보려면 `python3 -m export_controls.survey --no-links`.

## 사람이 하는 일

자동 수집 결과를 `high`로 올리지 않는다. 정부 고시나 공식 발표 원문일 때만 `high`다. 수출세를 금지로 올리지 않는다. 추정 HS를 넣지 않는다. 해제한 지 12개월이 지난 행은 지운다.

## 중국 공고 자동 감시 (2026-12-26부터)

`watch.py`가 매일 10:41 UTC(`.github/workflows/export_controls_watch.yml`)에 `watch_sources.json`의 목록 페이지를
한 번에 한 곳씩 6초 간격으로 읽는다. 2026-12-26 러너 프로브(`tools/ops/feed_probe.py`)로 확인한 접속 상태:

| 목록 | 결과 |
|---|---|
| 상무부 공고 목록 `mofcom.gov.cn/zcfb/blgg/gg/{연도}/index.html` | 200 · 링크 60여 개 · 제목 옆에 날짜 |
| 상무부 산업안전·수출입통제국 첫 화면 `aqygzj.mofcom.gov.cn/` | 일반 요청은 연결 재설정, 브라우저 헤더로 200. `flzc/gzjgfxwj`(상무부령) 포함 |
| 재정부 관세사(관세세칙위원회 공고) `gss.mof.gov.cn/gzdt/zhengcefabu/` | 200 · URL에 날짜 |
| 해관총서 공고 | 412 봇 차단 → 비활성. 상무부·해관총서 공동 공고는 상무부 목록에서 잡힌다 |
| 통제국 섹션 목록(`qdml/index.html`, `zhxx/index.html`) | 스크립트로 채워져 링크 없음 → 쓰지 않음 |

비교 규칙: 카탈로그 행이나 `us_china.json`이 인용한 URL·공고번호(제목 맨 앞 번호)면 「인용됨」. 인용된 공고번호를
언급하거나, 정지·연장·재개·취소 단어와 카탈로그 품목(희토류·갈륨 등)이 함께 나오면 「갱신 후보」, 그 밖의
수출통제 공고는 「신규 후보」. `baseline_on`(2026-12-26) 이전 공고는 품목·대미 공고만 후보로 올린다.
같은 공고가 두 섹션에 실리면 번호로 하나로 합친다. `acknowledged`는 사람이 원문을 읽고 같은 공고라고 확인한 URL이다.

결과는 `public/data/export_controls/watch.json`(수출통제 모니터의 「중국 수출통제 공고 자동 감시」 상자)과
`surveys/watch/latest.md`. 찾은 것이 바뀐 날에만 `claude/export-controls-watch-record` 브랜치에 커밋하고 그 PR을
열거나 갱신한다 — 그 PR이 알림이다. 상무부 목록이 모두 실패하면 상태가 `mofcom_unreachable`(「상무부 접속 불가」)로
기록된다. 그때 대안은 상무부 영문 사이트(`english.mofcom.gov.cn`, 보고서 파이프라인 `cn_mofcom_en`)와 BIS·백악관
등 미국 측 원문, 그리고 보도 인용(`pending_update`로만)이다.

**카탈로그는 고치지 않는다.** 후보마다 `pending_update_draft`가 있다. 원문을 읽고 행의 `pending_update`(보조)나
본문으로 옮긴 뒤, 그 URL을 행 `sources`에 넣으면 다음 실행부터 「인용됨」이 된다.

```bash
cd "New for anti/scripts"
python3 -m export_controls.watch --dry-run          # 네트워크 필요 (러너)
python3 -m unittest export_controls.tests.test_watch
```

## 미국 vs 중국 카드 (2026-12-26부터)

`public/data/export_controls/us_china.json`. 수출통제 모니터의 「미국 vs 중국」 탭에 현행 유예·만료일(맨 위)과
날짜순 조치·맞조치 타임라인을 그린다. 항목마다 정부 원문 링크(상무부·관세세칙위·백악관·관보·USTR·BIS)가 있어야 하고
(`validate`가 정부 호스트가 아니면 거부), 원문을 읽은 항목은 `verification: primary_text_checked` + `checked_on`,
목록 제목으로만 본 항목은 `pending_original`(화면 「보조 · 원문 확인 전」)이다. `responds_to`는 원문이 인과를
적은 경우에만 잇는다. 원문이 "2개월"처럼 종료일을 날짜로 적지 않은 유예는 `until: null` + `until_ko`로 둔다.

## 재확인 기한 표시

`review_valid_until`이 30일 안이면 행·칩·「재확인 기한」 상자에 D-n, 지나도록 `verified_at`이 그 날 이후로
갱신되지 않으면 「오래됨」이다. 유예가 갱신되면 원문을 읽고 `review_valid_until`과 `verified_at`을 고친다.
