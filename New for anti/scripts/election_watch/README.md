# Election watch — 세계 선거 창 (scaffold)

**소유: 데이터/파이프 = Grok · UI = Claude**
Grok 이관 문서: `HANDOFF_GROK.md` · UI 이관: `HANDOFF_CLAUDE_ELECTIONS_UI_V2.md`

이후 UI에 **「선거」패널**을 붙일 때 읽는 계약입니다.

## 제품 목표 (사용자 요구)

1. **올해 어디서** 선거가 있는지 (대선·총선·지선·재보궐·당대표)
2. **집권 정당** / 추적 정당
3. 당대표 선거 범위  
   - **대통령제**: 여당 + 제1야당  
   - **의원내각제**: 주요 정당 **최대 4개**
4. 재보궐 포함
5. **여론조사**: 전국 대선 경마형 배제 · **통치(국정) 지지율** 유지
6. **미국 예측시장**(Polymarket 등)을 선거 사이클 중 참고 확률 파이프라인으로
7. **주요 개각**은 속보·보드 모두 가치 있음 (1급)

깊이는 국가별 차등 적용한다. 미국만 연방+주 deep, 다른 1급은 국가별 특수 구조, 2급은 국가 단위와 선택적 광역 요약이다. 이란·사우디는 2급 지정학 특수형으로 권력기관·안보·에너지 축을 추가하고, 3급은 국가수반·집권축·핵심 일정이 기본이다. 한국을 포함한 각국 지방의원 개별 명단은 기본 범위가 아니다.

## 지금 하는 일 / 안 하는 일

| 함 | 안 함 |
|----|--------|
| `country_seed.json` 골격 + 시스템·정당 캡 정책 | 전 세계 자동 캘린더 완성 |
| 속보 RSS 선거·개각·통치지지율 (commodity_news) | app.js 선거 창 UI (T01 이후) |
| Polymarket Gamma API → `betting_markets` | 도박 UX / PredictIt(지역 제한 시 보류) |
| `elections_board_v1.json` 스냅샷 | LLM 전량 요약 |

## 실행

```bash
cd "New for anti/scripts/election_watch"
python3 run_refresh_cycle.py --build-derived
# ticker_v1.json 이 있으면 election / cabinet / governance 헤드라인 live 부착
# --no-betting 으로 Polymarket 호출 생략
```

산출: `public/data/elections_board_v1.json`, `elections_calendar_master_v1.json`, `elections_ui_manifest_v1.json`. UI는 매니페스트를 먼저 읽고 `ready / partial / disabled` 계약을 따른다.

미국 백악관 수석급은 공식 페이지만 자동 승격한다.

```bash
python3 -m election_watch.extract_usa_eop --fetch --merge-tier12 --write-report
# 또는
python3 run_refresh_cycle.py --refresh-usa-eop --build-derived
```

정본 `config/extracted/usa_eop.json` → `tier12_executives.json#countries.USA` → 보드 `executive_live.white_house`.  
주제별 보좌관(NSA·차르·특사·신앙 라인)은 같은 WHO PDF에서 분류해 `usa_wh_topical_advisors.json` 과 `executive_live.white_house.topical_advisors` 에 붙인다.  
공석 vs 미확인은 `usa_wh_office_status.json` → `executive_live.white_house.office_status`.  
월간 GitHub Actions YAML은 `ci/elections_eop_monthly.yml` (Claude가 `.github/workflows/`로 복사). 핸드오프: `HANDOFF_CLAUDE_ELECTIONS_EOP_ACTIONS.md`, `HANDOFF_CLAUDE_ELECTIONS_WH_ADVISORS.md`, `HANDOFF_CLAUDE_ELECTIONS_WH_VACANCIES.md`.

## 속보 연동 (commodity_news)

통과:

- 대통령/총선/지선/재보궐/당대표
- **개각·외교/재무/국방 장관 교체** (`cabinet_reshuffle`)
- **국정·통치 지지율** (`governance_poll`)

배제:

- 전국 대선 경마형 여론조사·RCP 평균 등

중요도 과다 속보는 `importance.json` (주요국 3급 > 비주요 2급 가능).

## 배팅 시장

`config/betting.json` → `election_watch.betting.fetch_us_election_markets`  
공개 Polymarket 검색/목록만 사용. `betting_markets.markets[]` 에 question·outcome 가격·volume.

## 데이터 채우기

`config/calendars/{usa,jpn,rus}_2026.json` 에 연도 일정을 넣고 `build_board.py`가 병합.  
시드·프로필의 `events_2026` 는 캘린더 파일이 우선. 교차 로그: `config/extracted/calendars_2026.json`.

## 학습 (문서/텍스트)

숫자 API 페인팅이 아님. → **`LEARNING.md`**

- 스펙트럼 규칙: `config/spectrum_rules.json` (공화·자민 = conservative → 지도 빨강)
- 중국 보고서: `config/china_report_sources.json` + `raw/china/CMPR_2025.{pdf,txt}`
- PLA 한국어 바이오: `python3 -m election_watch.build_china_pla_bios` → `config/china_pla_bios.json` (LLM 아님)
- Anti 문헌만: `HANDOFF_ANTIGRAVITY_CHINA_LIT.md` — JSON/파이프는 Cursor

## 1급 상태 · 파벌 (언론 교차)

| 파일 | 내용 |
|------|------|
| `config/tier1_status.json` | 뭐가 됐고 뭐가 남았는지 |
| `config/official_sources.json` | 선관위·공식 포털 |
| `config/usa_house_factions.json` | 하원 파벌 + HFC 119대 스냅샷(언론 교차) |
| `config/jpn_ldp_factions.json` | 자민 파벌/旧파벌 (読売·日経·연합 등) |

**2급 deep:** `GBR`·`ISR` (`extract_gbr_isr`) · `KOR` (`extract_kor`).  
**2급 composition:** `DEU`·`FRA`·`BRA` (`extract_tier2_fill`) — 여론 숫자 todo.  
**2급 scaffold:** `TWN`·`TUR`·`IND`.  
**2급 지정학 핵심:** `SAU`·`IRN` — 선거 경쟁성보다 왕실·최고지도자·안보·에너지·권력기관 중심. → `tier3_leadership_briefs.json` 특수 팩 + 각 프로필.
**3급 간략:** `ARE` — 연방 왕정·7개 토후국 지도자 카드 중심.
**학습 분석 정본:** `LEARNING.md` + `config/extracted/learning_analysis_v1.json` + `human_labels.jsonl`.

미국: 당대표 선거 없음 → 원내대표만. HFC는 공식 명단 없음 → NADA(2025-04) + Ballotpedia/Pew/CDC 교차로 32명 스냅샷 남김.

일본: 공식 파벌은 아소파만 존속(読売·47NEWS). 旧아베·모테기·기시다·니카이 등은 해산 후에도 회동 블록으로 언론 추적 → `ex_*`로 남김. 전체 명단은 변동 심해 count+출처만.

## 진행 중 중간 집계 (`race_progress`)

진행 중 레이스만 권역/주 단위 누적 + 클릭 드릴다운 계약.

| 파일 | 내용 |
|------|------|
| `public/data/race_progress_kor_v1.json` | 민주당 전당 순회 **중간** 득표 |
| `public/data/race_progress_usa_v1.json` | 2026 중간선거 **주별 프라이머리** 누적 + 주 클릭 시 당 승자 |
| `public/data/race_progress_bundle_v1.json` | 합본 + UI 계약 |
| `public/data/race_progress_preview.html` | 로컬 미리보기 (대시보드 app.js 미연동) |

```bash
python3 -m election_watch.build_race_progress   # USA 재생성 (KOR 스냅 유지)
python3 build_board.py --no-betting             # row.race_progress 부착 (KOR·USA)
```

미리보기: `public/data` 에서 정적 서버 후 `race_progress_preview.html` 열기.

- **KOR**: 단위 = 순회 권역; 클릭 → %/득표·시도 서브.
- **USA**: 2026은 대선 경선 아님(대선 프라이머리 2028). 단위 = 주; 클릭 → 상원·주지사·하원 샘플 승자. 승자 출처 The Midterm Project 파싱.

### 가중·합산 모델 (`aggregation`)

| 레이스 | model_id | 동일 가중? |
|--------|----------|------------|
| KOR 민주 전당 | `weighted_convention_hybrid` | **아니오** — 최종 **70%** 대의원·권리당원 + **30%** 국민여론; TK·경남 당원 **+5%**; 순회 중간은 권리당원 1순위 단순 누적 |
| KOR 국민의힘 (2025) | 동일 계열 | **80/20** (완료) |
| USA 2026 중간 프라이머리 | `independent_jurisdiction_first_past_post` | 관할 **독립**; UI 진척만 1주=1. 전국 가중합 **없음** |
| USA 대선 경선 (2028) | `delegate_allocation_…` | 대표 수·주 규칙 가중 — 2026 보드 밖 |

비교 정본: `public/data/race_aggregation_compare_v1.json` · 번들 `aggregation_compare`.

## UI 스케치 (나중)

```
[2026 선거 맵/리스트]
  국가 · 체제 · 집권당
  다가오는 일정 (D-day)
  진행 중 race_progress (KOR 순회 / USA 주 롤링)
  예측시장 스트립 (US cycle)
  통치지지율 헤드라인
  개각 / 관련 속보
```

## 미국 슈퍼팩 공시 분석

`python3 build_superpac.py --cycle 2026` · `FEC_API_KEY` 또는 `DATA_GOV_API_KEY` 사용.
연방 후보 명부와 정정된 정기 독립지출을 별도 주별 JSON으로 발행한다. 지도용 후보·정당·경선·단체·선거구 조회 계약을 제공하고, 주지사 독립지출은 CA·NY·WA의 구현된 주 공시 양식만 부분 수집한다. 주지사 전국 지출 자동 수집은 미지원이다. 2026 후보 대진은 NGA 33개 주와 검토한 공식 본선 명부 3개 주를 합쳐 36개 선거 주를 연결한다. 후보 명부가 있다고 지출 또는 여론조사가 확보된 것은 아니다. [2026-10-07 데이터 보강 기록](../../../docs/ops/handoff/2026-10-07-codex-governor-coverage.md)과 [원본 계약·제한](SUPERPAC_PIPELINE.md)을 참고한다.

### 미국 지도 선거자금 백엔드 인수

- [Claude UI/배포 인수인계](HANDOFF_CLAUDE_SUPERPAC_BACKEND.md)
- 실행: `python3 refresh_superpac.py --plan` / `python3 refresh_superpac.py --cadence daily`
- 지도 계약 생성·대조: `python3 build_superpac_map.py` / `python3 validate_superpac_map.py`
- 주지사 대진 명부 갱신: `python3 refresh_governor_matchups.py` (NGA 형식·36개 선거 주 검증, 주 공식 명부 보완은 검토 스냅샷)
- 주간 여론조사 수집 코드는 `config/governor_matchups/2026.json`을 적용한다. 이 명부 갱신 명령 자체는 정기 Actions에 새로 설치하지 않았다.
- 워싱턴 주지사 단독 수집: `python3 build_governor_finance.py --cycle 2024`
- 비활성 Actions 설치 템플릿: `ops/us_superpac_refresh.yml` (Claude가 설치·배포)

## 미국 정치 뉴스·정책 브리핑

정치 → 미국 → **뉴스·정책 브리핑**에서 최근 30일 수집분을 조회한다. **정책·공식 발표** 탭은 백악관 브리핑·성명, 팩트시트, 대통령 조치, 재무부·국무부 공식 자료, 하원의장실, GovInfo 의회의사록, 민주당 전국위원회, 하원 공화당 원내대표실 발표를 제공한다. **뉴스·해설** 탭은 등록 매체의 백악관·연방 상원·연방 하원 및 주요 인물 검색 RSS와 Religion News Service의 미국 종교·정치 보도를 제공한다. 검색 기사 링크는 Google News를 경유한다. 인물 이름이 제목에 없는 위트코프 해설·논평은 검색 연관으로 표시한다.

행정부 카드의 **재무부 공식 발표**와 **국무부 공식 발표**는 부처가 선택된 정책 탭을 연다. 재무장관·국무장관 카드의 공식 발표 버튼은 해당 인물로 바로 필터링한다. 재무부는 공식 웹 목록이 사용하는 JSON 색인에서 게시일과 원문을 읽고, 본문에서 인물 언급을 찾는다. 원문 본문을 읽지 못한 항목은 제목으로 표시하며 이미 확인한 같은 문서는 이전 본문 분류를 유지한다. 국무부는 공식 Substack 피드의 기고·연설과 공식 YouTube 채널의 일반 영상 Atom을 사용한다. 영상 설명의 채널 소개 문구는 인물 매칭에서 제외한다. 국무부 본사이트 보도자료 RSS는 접근이 제한되어 이 경로에 포함하지 않는다.

행정부 화면의 내각을 열면 부처별 카드와 기관 공식 자료 버튼이 표시된다. 대통령실의 위원회·실·국 카드도 같은 방식으로 해당 조직의 자료를 연다. 기관 자료에는 발행처 자료와 제목 또는 공식 설명에서 그 기관이 식별되는 자료가 포함된다. 행정부 안의 조직과 부처 연결은 [기관 목록](config/usa_politics_executive_institutions.json)을 따른다.

국방부(DoD)는 공식 보도자료와 브리핑·회담 속기록 RSS를 각각 읽는다. 국가정보국(ODNI)은 공식 YouTube Atom, 연방관보, 직접 확인한 공개 보고서를 연결한다. ODNI 뉴스룸은 자동 요청에 HTTP 403을 반환해 카드에서 원문 목록으로 직접 이동할 수 있게 했다. 두 기관의 관련 언론 보도는 별도의 검색 피드에서 제목을 대조한다.

**소셜 게시물** 탭은 독립 아카이브 Trump’s Truth의 공개 RSS에서 트럼프가 직접 올린 게시물의 제목 일부, 게시 시각, 주제와 Truth Social 원문 링크를 표시한다. 계정과 원문 ID를 대조하고 삭제·인용·재게시 항목을 제외한다. 인물 카드와 소셜 탭에서 주요 인물의 X 프로필을 열 수 있다. X 게시물 자동 수집은 개발자 앱과 [X API 인증](https://docs.x.com/x-api/posts/timelines/introduction)이 필요하다.

**주요 보고서** 탭은 [공식 발간물 목록](config/usa_politics_major_reports.json)을 발행 기관·대상 국가·주제로 조회한다. 상·하원에서 의회예산처와 미중 경제안보검토위원회 자료를, 행정부의 국방부·국가정보국 카드에서 각 기관의 보고서를 열 수 있다. 보고서는 발간일을 보존하며 뉴스의 최근 30일 보관 기준을 적용하지 않는다. 새 발간물은 원문과 날짜를 확인한 뒤 목록에 추가한다. `--reindex-reports`는 외부 피드에 접속하지 않고 보고서 목록만 갱신한다.

연방관보 공개 색인은 기관별 최근 공고·규정안·최종 규정을 별도 유형으로 받는다. 증거가 있는 다기관 문서는 같은 문서로 보존한다. [직접 확인한 공식 발표](config/usa_politics_verified_releases.json)는 첫 자동 수집과 구분해 표시하며 30일 기준을 적용한다. 자동 수집을 실행하지 않은 새 출처는 미확인으로 표시한다. 기존 자료와 직접 확인한 문서로 기관 연결을 갱신할 때는 `--reindex-executive`를 사용한다. 이 명령은 기존 자동 수집 시각을 유지한다.

미국 행정부·상원·하원 카드는 관련 공식 발표와 보도를 각각 한 건씩 미리 보여 준다. 더 보기에서 해당 기관과 탭이 선택된다. 의회의사록은 양원의 공식 발표 보기에 공통으로 표시한다. 행정부와 양원 카드의 주요 인물 목록, 내각·수석 보좌진·원내지도부 인사 버튼은 개별 인물 필터를 먼저 선택한다. 행정부의 신앙 보좌관 카드는 종교·신앙 필터를 선택한다.

인물 목록은 기존 미국 행정부 명부와 양원 원내지도부 자료를 읽어 생성한다. 백악관 지도부, 장관·내각급, 수석·특별 보좌진, 미국 특사, 양원 원내지도부를 연결한다. 정당 전국위원회와 해외 협상 상대처럼 기존 명부 밖의 인물은 [별도 확인 명부](config/usa_politics_people.json)에 출처와 기준일을 저장한다. 러시아 측 특사는 협상 상대에 표시한다. 수집기는 명부의 이름과 등록된 표기 변형으로 인물 검색 RSS를 만들고 기사 제목과 직접 제공되는 RSS 설명을 대조한다. 명부에 있어도 최근 기사나 공식 문서가 확인되지 않은 인물은 해당 탭에 빈 결과를 표시한다. 저장된 헤드라인만 갱신할 때는 `--reindex-people`을 사용한다.

기관, 공식 발표·보도 유형, 인물 태그는 주제 분류와 독립적이다. 주제는 제목과 원천 RSS 설명의 일치 표현을 비교해 미국 국내 정치, 경제·금융, 외교·안보, 통상·산업, 종교·신앙 가운데 주분류와 보조분류를 부여한다. 종교 자유·정교 관계·종교 단체 및 공동체·종교 절기를 다룬 정치 자료를 종교·신앙으로 조회할 수 있다. 근거가 부족한 항목은 미분류로 둔다. 검색 RSS는 기사 제목을, 직접 제공되는 RSS는 제목과 설명을 사용한다.

저장소 루트에서 공개 RSS를 다시 수집한다. API 키와 Python 외부 패키지는 필요 없다.

```bash
python3 'New for anti/scripts/election_watch/refresh_usa_politics_news.py'
```

출처와 매체 목록은 [config/usa_politics_news_sources.json](config/usa_politics_news_sources.json), 주제 규칙은 [usa_politics_topics.py](usa_politics_topics.py)에 있다. 게시 파일은 `New for anti/public/data/usa_politics_news_v1.json`이다. 개별 출처 수집에 실패하면 유효기간 내 이전 행을 표시하고 상태를 남긴다. 전체 수집 실패 시 파일을 유지하고 실패 코드로 종료한다.

[6시간 주기 Actions 템플릿](ops/us_politics_news_refresh.yml)은 선거 수집기 운영 패턴을 따른다. 운영 설치 시 `.github/workflows`에 옮기고 `deploy.yml`의 `workflow_run.workflows`에 `Refresh US politics news`를 등록한다.
