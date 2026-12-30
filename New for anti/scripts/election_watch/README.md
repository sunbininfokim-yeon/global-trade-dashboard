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

정치 → 미국 → **뉴스·정책 브리핑**에서 최근 30일 수집분을 조회한다. **공식 발표·발언** 탭은 백악관 브리핑·성명, 팩트시트, 대통령 조치, 재무부·국무부 공식 자료, 하원의장실, GovInfo 의회의사록, 민주당 전국위원회, 하원 공화당 원내대표실 발표를 제공한다. **언론 기사** 탭은 등록 매체의 백악관·연방 상원·연방 하원 및 주요 인물 검색 RSS와 Religion News Service의 미국 종교·정치 보도를 제공한다. 검색 기사 링크는 Google News를 경유한다. 인물 이름이 제목에 없는 위트코프 해설·논평은 검색 연관으로 표시한다.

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

### 교체·퇴임과 자동 갱신

수집할 때마다 미국 [백악관](https://www.whitehouse.gov/administration/), [내각](https://www.whitehouse.gov/administration/cabinet/), [하원 사무처](https://clerk.house.gov/Members/ViewLeadership), [상원](https://www.senate.gov/senators/leadership.htm), 영국 [의회 Members API](https://members-api.parliament.uk/index.html)의 명부를 확인한다. 확인된 직책의 현재 인물은 행정부·의회 카드와 현직자 뉴스 검색에 같이 반영된다. 백악관 비서실장·수석 보좌관·특사도 기존 백악관 인사 명부에서 직책을 식별할 수 있는 경우 같은 재임 기록에 연결한다. 그 명부의 기준일은 수집을 실행한 날짜와 별도로 표시된다. 공식 상원 사이트를 읽지 못했을 때는 해당 회기의 유효 기간이 남아 있는 대시보드 상원 명부를 사용한다. 회기 종료일이 지나면 후임을 확인할 때까지 종료된 회기의 직책을 현재 명단에서 제외한다. 각국 정당의 일부 당직자와 중앙은행 인사는 기존 기준일과 별도 출처를 사용한다.

스냅샷의 `office_rosters`는 명부별 확인 상태·시각을, `office_terms`는 직책별 인물과 재임 기간을 보존한다. 공식 시작일이 있으면 그 날짜부터 새 인물로 분류하며, 날짜를 제공하지 않으면 공식 명부에서 교체를 처음 확인한 현지 날짜를 사용한다. 명부 요청 실패 시 마지막 성공 명부를 사용한다. 퇴임자의 개인 발언은 기사 날짜 기준으로 전 소속 기관에서 빠진다. 재임 중 보도, 기관 자체 발표, 기관의 독립적인 역할을 함께 다룬 보도는 계속 조회된다. 다른 추적 대상 직책에 재임 중인 인물은 새 직책의 기사에 연결된다.

[6시간 주기 Actions 템플릿](ops/us_politics_news_refresh.yml)은 등록된 미국·영국·프랑스의 공식 명부와 브리핑을 갱신한다. 운영 설치 시 `.github/workflows`에 옮기고 `deploy.yml`의 `workflow_run.workflows`에 `Refresh US politics news`를 등록한다.

### 영국 브리핑과 중앙은행 인물

정치 → 영국에서 총리실·행정부·의회 블록으로부터 기관 또는 인물을 선택할 수 있다. GOV.UK 부처 Atom, 영국 의회 법안 RSS와 영란은행의 공식 뉴스·연설 RSS를 언론 기사와 별도 탭에 표시한다. [영국 출처 설정](config/gbr_politics_sources.json)은 검증한 국가안보 보좌진, 양원 및 정당 지도부, MPC 위원과 주요 보고서를 포함한다. 언론 제목이나 직접 배포된 RSS 설명에서 인물 이름을 찾는다. 본문을 대조한 기사도 원문과 함께 저장할 수 있다. 영국 국가안보보좌관처럼 국가가 분명한 직책은 명부의 현직자에게 연결한다. 검색 RSS 제목에 이름이나 직책 근거가 없으면 특정 인물 보도로 자동 연결하지 않는다.

내각과 공식 야당 그림자 내각은 수집할 때마다 [영국 의회 Members API](https://members-api.parliament.uk/index.html)의 현재 공식 직위와 임기에서 확인한다. 각 인물을 이름과 확인 가능한 직책으로 연결하고 상·하원 원내 업무 대표와 원내총무도 포함한다. 의회·정당 블록에서 주요 당직자와 그림자 내각 인물을 볼 수 있다. 공식 API에 새 직책과 현직자가 올라오면 이름 목록·기사 추적·해당 카드에 추가한다. 별도 분류가 등록되지 않은 부처의 장관은 정부 항목에서 볼 수 있다. API 확인 실패 시 마지막 성공 명부와 확인 시각을 보존한다. 국가안보보좌관은 [GOV.UK 공식 현직자 페이지](https://www.gov.uk/government/organisations/national-security/about)에서 별도로 읽고, 같은 방식으로 행정부 카드와 기사 검색 대상을 갱신한다.

영국 수집기는 제목과 발행처 RSS 설명에 더해 설정에 등록한 발행처의 공개 HTML 원문을 확인한다. 직접 URL만 사용하며 `robots.txt`를 적용하고 본문을 읽는 요청을 회차·도메인별로 제한한다. 원문 요청이 실패하면 제목·발행처 RSS 설명에서 확인한 근거를 사용한다. 기사 전체 텍스트는 저장하지 않으며 인물별 태그에 근거 위치와 매칭한 이름 또는 직책만 남긴다. 직책은 기사 날짜에 유효한 명부를 대조하고 같은 직책에 여러 사람이 있으면 이름 없이 1명을 선택하지 않는다. 스냅샷의 `article_crawl`은 원문 요청과 확인 결과의 집계다.

미국 화면에는 연준 이사회와 FOMC 정위원·대체 위원, 영국에는 영란은행 MPC 위원을 연결했다. 중앙은행 기관 필터에서 금리 발표·연설이나 관련 보도를, 인물 필터에서 개별 인사의 발언과 기사를 조회한다. 미국 FOMC 명부는 연도별 교대가 반영되도록 공식 명부를 확인해 갱신한다.

```bash
python3 'New for anti/scripts/election_watch/refresh_gbr_politics_news.py'
```

### 새 국가 정치 브리핑 연결 기준

1. 국가별 공식 인사 출처와 보도자료·공식 보고서·언론 피드를 등록한다. 공식 명부의 직책 ID를 우선 사용하고, 자체 ID가 필요하면 인물 이름과 분리한 고정 ID를 만든다.
2. 명부 응답을 `office_rosters`로 기록한다. 원천 명부의 식별자, 확인 상태·기준일, 현재 직책과 인물, 공식 출처 URL을 보존한다. 전체와 일부 명부를 구분해 부분 응답이나 요청 실패를 퇴임으로 처리하는 일을 방지한다.
3. [공통 재임 모듈](politics_office_terms.py)의 `reconcile_terms`로 직책별 재임 기간을 갱신한다. 기사 발행일을 현지 날짜로 변환하고 같은 재임 기록으로 카드, 현직자 검색과 기관 귀속을 계산한다. 별도 등록 기관과 뉴스 태그는 정책 발표·뉴스·보고서 화면에서도 같은 키를 사용한다.
4. 대시보드의 국가별 브리핑 등록과 주기 실행에 파이프라인을 연결한다. 후임 교체, 새 직책, 퇴임자의 과거 기사, 명부 요청 실패를 검증하고 날짜만 바뀌어 발생한 빈 결과와 실제 공석을 구분한다.

### 프랑스 정치 브리핑

프랑스 행정부·대통령실·총리실·의회·정당 화면에 기사, 공식 발표, 보고서와 현직 인사를 연결한다. [엘리제 RSS](https://www.elysee.fr/feed), [정부 RSS](https://www.info.gouv.fr/rss/actualites.xml), [DILA 관보 공개자료](https://echanges.dila.gouv.fr/OPENDATA/JORFSIMPLE/), 하원 보도자료 RSS와 [상원 공식 RSS](https://www.senat.fr/flux-rss.html)를 개별 집계한다. 관보 자료는 최근 증분 파일에서 법률·오르도낭스와 일부 정책 관련 포고령을 선별한다. 외부 매체는 프랑스어 RSS 검색에서 허용된 발행처의 헤드라인을 사용한다.

인사 기준은 공개 입력 `New for anti/public/data/personnel/FRA.json`이다. 초기 검증에는 [인사 PR #1269](https://github.com/sunbininfokim-yeon/global-trade-dashboard/pull/1269)의 지정 커밋 `51b67c5cdbf7213aff79a864c2c52674a19ebc37`을 사용했다. PR 인사 파일을 검증하려면 `refresh_fra_politics_news.py --personnel <파일> --personnel-ref <커밋>`으로 실행한다. 검증 중에는 인사 PR과 뉴스 변경을 독립적으로 유지한다.

엘리제 공식 비서진과 정부 구성 페이지에서 확인되는 직책은 수집 주기마다 갱신한다. 하원 의장·원내대표는 [하원 공개 의정 데이터](https://data.assemblee-nationale.fr/acteurs/deputes-en-exercice)에서 임기 시작일·종료일을 읽고, 상원 원내대표는 [상원 공식 교섭단체 명부](https://www.senat.fr/senateurs/grp.html)에서 확인한다. 정당 지도부와 일부 참모는 날짜가 붙은 검증 인사 명부에서 갱신한다. 초기 인사 PR이 반영되기 전엔 기존 공개 파일의 더 오래된 명부로 새 스냅샷을 덮지 않는다. 정부 RSS 접근 장애 시 직접 확인한 마티뇽 발표는 공식 원문 확인으로 표시한다. 읽던 공식 출처가 응답하지 않으면 현재 결과를 오래된 명부로 덮지 않는다. 본국의 국내정치·경제/재정·외교/안보는 프랑스어 주제 표현과 함께 분류한다.


### 정치 논객 기사 (GDELT)

- `refresh_us_influencer_news.py` 가 GDELT Article List 공개 파일에서 제목에 논객 이름이 있는 영어 기사를 찾아 `public/data/usa_influencer_news_v1.json` 에 최근 30일치를 둔다. 여섯 시간마다 지난 수집 이후만 읽는다.
- GDELT 데이터는 용도 제한 없이 재배포할 수 있고 출처와 링크 표시가 조건이다. 기사 권리는 언론사에 있으므로 제목, 매체명, 링크만 저장한다. 본문, 요약, 사진은 저장하지 않는다.
- 인물과 매체는 [설정](config/usa_influencer_news.json)에서 고친다. 성만 나온 제목은 미국 정치 낱말이 함께 있을 때만 받는다.
- Google News RSS는 개인용 피드 리더 밖의 사용을 금지하므로 새로 붙이지 않는다. 남은 Google News 수집은 GDELT나 재사용이 허용된 피드로 차례로 바꾼다.

### GDELT 기사 검색 (미국 브리핑)

- `gdelt_headlines.py` 는 기존 검색식을 GDELT 공개 기사 목록에서 찾아 RSS 모양으로 돌려준다. 결과 링크는 언론사 원문이다. `search_through` 다음부터 읽고, 처음에는 30일치를 읽는다.
- AP, Reuters, NYT, WSJ, Washington Post, Politico, Axios, The Hill은 GDELT에 거의 없다 (2026-12 30일 집계). 재사용이 허용된 직접 RSS를 따로 붙여야 나온다.

### 브리핑 발행 순서와 언론사 표시

- 브리핑은 공식 발표·발언으로 먼저 열린다. 정부·의회·중앙은행이 발행한 보도자료, 연설·의회 증언, 회견 원문은 공식 발표·발언에 배치한다. 발행기관이 확인된 보고서는 주요 보고서에서 본다. 공직자의 발언을 매체가 인용하거나 요약한 결과는 언론 기사에 둔다. 언론 보도·해설·논평은 이 탭 안에서 구분하며 행정부·의회 카드에서는 별도 버튼으로 연다.
- 미국·영국·프랑스 브리핑의 **미 연준 기사**와 **미 연준 공식 발언·발표**는 같은 기관 키 `federal_reserve`로 연결한다. 기사 수집은 영어의 Fed·Federal Reserve·FOMC와 프랑스어의 Réserve fédérale를 검색한다. 영란은행과 프랑스 국내 기관 태그는 독립적으로 유지한다.
- [매체 설정](config/politics_press.json)에 국내 주요 매체를 도메인별로 등록한다. 진보권·보수권·통신사 및 공영·전문 매체 묶음마다 검색을 실행해 단일 통합 검색에서 한쪽이 밀리는 현상을 줄인다. 검색 기사와 직접 RSS는 확인된 발행처로만 연결한다. 기사 발행일과 매칭을 유지하고 수집 건수의 정치 성향별 균등 배분은 요구하지 않는다.
- 매체 옆의 성향은 링크된 평가·연구의 범위와 방법을 따른다. 미국은 온라인 보도와 사설을 별도 평가하는 경우 이를 나눈다. 영국·프랑스는 각국 언론 연구에서 확인한 매체 수준의 분류를 사용한다. 공영방송·통신사·경제 전문지는 매체 유형으로 표시한다. 근거가 부족한 매체는 성향 근거 미등록으로 표시하며, 개별 기사나 기자의 성향은 추정하지 않는다.
- 다음 국가는 매체 설정에 현지 언어 검색어, 주요 발행처, 그 나라 맥락에서 확인한 평가 출처와 범위를 등록한다. 한국은 조선·중앙·동아, 한겨레·경향처럼 서로 다른 편집 전통의 주요 종합지와 한국경제·매일경제 등 경제 전문지, 통신·공영 출처를 함께 검토한다. 국가별 분류 항목은 적용 전에 확인하고, 공식 원문과 인용 보도가 섞이지 않는지 및 상반된 매체 묶음의 실제 수집을 확인한다.

## 미국 여론 지표 (`usa_opinion_polls_v1`)

`refresh_us_opinion_polls.py` → `public/data/usa_opinion_polls_v1.json`. 하루 두 번 `us_opinion_polls_refresh.yml`.

- 자동: VoteHub API(전국 지지도·2028 경선, CC BY 4.0), Emerson 주별 RSS(한 문장에 찬반이 함께 있을 때만).
- 수기: `config/usa_polls/opinion_2026.json`. 원문을 대조한 주별 조사와 법안·정책 문항. `--check-config` 로 검사.
- 법안 연결은 `relation` 으로 구분한다: `bill`(법안을 직접 물음), `provision`(핵심 조항), `issue`(관련 쟁점).
- 무료 이용 조건을 지킬 수 있는 출처만 쓴다. 기관마다 `source_terms` 에 근거를 적어야 하고, 없으면 `--check-config` 와 수집이 멈춘다.
  - YouGov(비상업용 한정·자동 추출 금지), CBS(조건 미확인): 수치 없이 `policy_links` 로 원문만 연결.
  - KFF(CC BY-NC-ND): 유료 화면에 쓰지 말 것. PDF 직접 링크 금지.
  - Wave Research(체계적 수집 금지), Civiqs(접근 차단): 링크만.
- 화면 섹터는 `sector`(president·party·next·mood)와 주별·법안으로 나뉜다.
- 2026 후보 대결 조사(`refresh_live_polls.py`)는 선거가 끝나 예약 수집을 멈췄다.
