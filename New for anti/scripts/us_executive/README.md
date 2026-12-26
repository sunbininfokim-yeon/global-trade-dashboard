# 미국 행정부 보드

정책 › 미국 › 행정부 화면의 데이터. 부처 17곳(대통령실, USTR, 내각 15개 부처)마다 보고서, 백악관 지시, 연방관보 규제, 의회 법안·법률, 예산을 묶는다.

```bash
cd "New for anti/scripts/us_executive"
python3 -m unittest discover -s tests
python3 build.py --inspect          # 전체 수집
python3 build.py --only reports     # 한 엔진만
python3 build.py --publish-only     # 수집 없이 state/ 로 화면 파일만 다시 만들기
```

자동 실행: `.github/workflows/us_executive_refresh.yml` (하루 두 번).

## 엔진

| 파일 | 하는 일 | 출처 |
|---|---|---|
| `reports.py` | 부처별 보고서, 분류, 초록 | 기관 발행 페이지·피드·연도별 자료실, GovInfo CMR, GAO, 하원 의회기록, ERIC, USGS, 대표 보고서 공식 URL |
| `directives.py` | 행정명령·각서·포고 → 지시·협의·언급된 부처 | Federal Register 원문 |
| `rules.py` | 행정명령을 인용한 규제, 중요 규제 | Federal Register API |
| `legislation.py` | 위원회를 통과한 법안과 법률 → 부처 | Supabase `bills` (의회조사국 요약) |
| `budget.py` | 지출 실적과 정부안 | `public/data/us_budget/budget_live_v1.json` |
| `korean.py` | 제목·초록 번역 (선택) | Gemini. 키나 할당량이 없으면 영어 그대로 |

## 규칙

- **부처 연결에는 근거 문장이 있어야 한다.** `text.affected_departments` 가 공식 명칭을 찾은 문장을 `evidence` 로 남긴다. 부처 명칭은 `config/departments.json` 이 정본이고, VA·State 같은 약칭은 주 이름과 겹쳐 넣지 않는다.
- 명령 끝의 상용구(게재 비용 부담 부처, OMB 권한 조항)는 영향으로 세지 않는다.
- 행정명령과 규제는 **제목이나 초록이 명령 번호를 인용할 때만** 잇는다. 본문 인용은 상용구가 많아 쓰지 않는다.
- 초록은 발행기관의 글이다. `abstract_source` 가 출처(feed·page·description·pdf·tables·record·catalogue)를 말한다. 없으면 비워 둔다.
- PDF 초록은 요약·주요 내용 제목 아래의 첫 문장부터 가져온다. 문장 없이 표만 실은 통계는 수록 표 제목을 싣고(`tables`), 안내문·각주는 싣지 않는다. 문장이 작성 방법 설명뿐인 간행물은 출처 설정에 `"numeric": "tables"` 를 준다.
- 자동 접근을 거부하는 사이트는 우회하지 않는다. CMR과 `pinned` 링크로 채운다. 이런 문서는 초록이 비어 있을 수 있다.
- 엔진이 실패하거나 결과가 절반 아래로 줄면 `state/` 의 이전 결과를 유지하고 `index_v1.json` 의 `status` 에 남긴다.

## 보고서 추가

`config/report_sources.json` 에 출처를 넣는다. `series` 의 `match` 가 제목과 맞으면 '주요 보고서'가 되고 보관 기한(540일)을 적용받지 않는다. 목록 페이지를 기계가 읽을 수 없는 대표 보고서(국방전략, 국가안보전략 등)는 `pinned` 의 `items` 에 URL 을 한 줄씩 넣는다. **새 판이 나와도 자동으로 바뀌지 않으므로 직접 추가해야 한다.** 404 가 된 URL 은 화면에서 빠진다.

### 중심 분야 (광산·재무·농무·USTR)

`config/focus.json` 이 세부 주제를 정한다. 위에서부터 처음 맞는 주제 하나에 들어간다(`source` 출처 id, `series` 묶음 이름, `match` 영어 제목). 재무·농무·USTR 은 그 부처 보고서 전부를, 광산은 부처를 가로질러 제목이 맞는 것만 담아 `mining_v1.json` 을 만든다. 주제를 고치면 `python build.py --publish-only` 로 다시 나눈다. 재수집은 필요 없다.

서버가 바빠서 못 읽은 문서(시간 초과, 502 등)는 `again` 으로 세며 다섯 번까지 다시 묻는다. 연속 6번 실패한 서버는 그 회차에서 더 부르지 않는다. PDF 는 별도 프로세스에서 45초까지만 읽는다.

출처 종류: `nmic`(USGS 광물별 월간조사·연간요약, 색인에서 광물 목록을 스스로 찾는다), `pubs`(ESMIS 간행물 하나당 출처 하나), `monthly`(주소에 연월이 든 파일. 없는 달은 버린다), `current`(같은 주소에서 늘 최신호가 열리는 문서. 지난 호는 링크가 달라지므로 남기지 않는다), `embedded`(목록이 페이지 안 JSON 에 있는 곳). URL 의 `{year}` 는 올해로 바뀐다. 출처별 마지막 결과는 화면의 "자동 수집 출처"에 그대로 나온다.

`pages` 가 있는 출처는 자료실을 `BACKFILL_FROM`(2026-01-01)까지 한 번 거슬러 읽고(`deep` 표시), 그 뒤에는 새 항목이 있는 쪽까지만 읽는다. 다시 소급하려면 `state/reports.json` 에서 그 출처의 `deep` 을 지운다.

GAO 월별 목록은 부처 표시가 없어서 제목에 부처나 소관 사업 이름이 있는 것만 `match` 정규식으로 나눈다. 의회기록(`record`)은 부처가 하원에 보고서를 제출했다는 기록이며 보고서 원문이 아니다. 화면에도 그렇게 표시한다. 무기 수출 통보와 규칙 제출은 뺀다.

제목이나 초록 처리 방식을 고쳤을 때는 `state/reports.json` 에서 해당 출처의 행을 지워야 다시 읽는다. PDF 초록 규칙(`prose_from`·`tables_of`)을 고쳤을 때는 `reports.PARSER` 를 올리면 이미 읽은 PDF를 새 글 다음 순서로 다시 읽고, 바뀐 초록은 번역도 다시 한다. 다시 읽지 못하면 이전 초록을 유지한다. 백악관 문서는 `directives.PARSER` 를 올리면 다시 읽는다.

## 출력

`public/data/us_executive/index_v1.json` (첫 화면), `<부처>_v1.json` (부처 화면), `orders_v1.json` (행정명령 상세의 부처별 영향).

## 장관·부장관·국장급 발언 (`voices.py`)

보고서와 출처도 주기도 달라서 따로 돈다. `us_executive_voices_refresh.yml` 이 하루 네 번 `python voices.py` 를 실행하고 `voices_index_v1.json`(첫 화면)과 `voices_<부처>_v1.json`(부처 화면의 두 탭)을 만든다. 상태는 `state/voices.json`, 번역은 `state/voices_ko.json`.

- **직위자** `config/officials.json`. 부처, 등급(`secretary` 장관급 / `deputy` 부장관급 / `bureau` 차관·국장급), 직위, 이름, 본인 계정 `x`, 기관 계정 `agency_x`. OPM 명부의 이름이 다르면 `plum_name`, OPM 명부보다 새로 바뀐 사람은 확인한 공식 페이지를 `source` 에 넣는다(보도면 `source_label` 에 "임명 보도"). 인준 직후처럼 덧붙일 말은 `note`, 물러났다 돌아온 사람은 돌아온 날을 `since`. 본인 계정은 게시물의 작성자 이름을 oEmbed 로 확인한 것만 넣고, 모르면 비운다.
- 실행할 때마다 OPM PLUM 명부, 정치 보드의 내각 명단(백악관), 위키백과의 부처별 임명 목록을 다시 읽는다. PLUM 은 몇 달씩 늦으므로(12월에 읽은 것이 6월 기준) 임명 목록에 퇴임일이 있으면 그쪽을 따라 화면에 퇴임일을 표시한다. 장관이 바뀌면 이름은 바로 따라가고 계정은 확인 전까지 뗀다. 명부에서 사라진 사람은 화면에 '재직 재확인 필요'로 나오고 로그에 `CHECK` 로 찍힌다. **차관·국장급 교체는 이 표시를 보고 손으로 고친다.**
- **X 게시물** 검색은 게시물 주소만 준다. 본문과 작성자는 X 공식 oEmbed 가 준 것만 싣는다. 그래서 언어모델이나 색인이 지어낸 글은 들어올 수 없다. 주소를 찾는 길은 둘이다.
  1. 레포 시크릿 `XAI_API_KEY` 가 있으면 그록의 `x_search`(우리 계정만, 직전 수집 이후). 모델은 레포 변수 `XAI_MODEL` 로 바꾼다. 게시물 조회 수로 과금된다.
  2. 없거나 실패하면 구글 뉴스 색인(`site:x.com/<계정>`). 색인에 오른 글만 나온다.
- **언론 인터뷰·기자회견** 구글 뉴스 제목이 그 사람을 가리키고 인터뷰나 기자회견임을 밝힌 것만 남긴다(`voices.interview_kind`). 성만 같은 다른 사람, 인터뷰에 대한 논평은 뺀다. 의회 증언(`testimony`)은 부처 화면의 `의회 보고·증언` 탭으로 간다. 이 탭의 보고서는 `text.to_congress` 가 가른 것(법정 제출 보고서, 의회기록 접수분, 제목이 "Report to Congress"인 것)이고 `보고서` 탭에는 나오지 않는다. 남은 제목은 Gemini 가 "본인이 직접 말했는가"를 한 번 더 가리고(`korean.judge`), 답을 받은 것만 싣는다. 2026-01-01 부터 한 번 소급한다(`checked` 의 `b:` 표시).
- **대통령** 트루스소셜 글은 공개 아카이브 trumpstruth.org 의 RSS(`us_exec/truth.py`, 무료·키 없음)에서 45일치를 둔다. 기자회견은 전체를 기록하는 곳(Roll Call·C-SPAN·백악관)만, 인터뷰는 제목에 interview 가 있는 것만 찾는다. `정치 → 미국 → 행정부` 의 대통령 카드 아래 패널(`usa-president-voice.js`)도 같은 `voices_white-house_v1.json` 을 읽는다.
- **비용** 그록은 돌려준 게시물 수로 과금하므로 하루 한 번(`GROK_HOURS`)만, 지난번 이후 것만 묻는다. 광산별·키워드 X 검색은 비용 때문에 하지 않는다(2026-12-25 사용자 결정).
- 구글 뉴스 주소는 브라우저로 열어 원문 주소로 바꾼다. 못 바꾸면 '구글 뉴스 경유'로 표시한다. 429 가 오면 그 회차 검색을 멈추고 오래 못 본 사람부터 다음에 잇는다.
- 직위는 현재 직위다. 직위자를 바꾸면 이전 사람의 발언은 화면에서 빠지고 `state` 에는 남는다.

## 트위터(X) 글을 다룬 보도 (`x_news.py`)

X를 직접 읽지 않는다. 장관급이 X에 쓴 글을 다룬 기사를 Google 뉴스에서 찾아 싣는다. X·Grok 비용이 없다.
워크플로 `us_executive_x_news_refresh.yml`(하루 4회), 출력 `public/data/us_executive/x_news_v1.json`, 상태 `state/x_news.json`.
명단은 `voices.py`가 만든 `state/voices.json`의 `people`을 쓴다.

1. 검색: 장관은 한 사람씩, X 계정이 확인된 부장관·국장급은 네 사람씩 `("on X" OR "X post" OR tweet …)`.
2. 기사 열기: 본문에 "본인이 X에 썼다"는 문장이 있는지, 본인 글 링크가 있는지 본다. 링크된 글의 문구는 X oEmbed로 확인한다. 막는 사이트는 우회하지 않는다.
3. 판정(Gemini): 본인이 X에 쓴 공적인 내용을 다룬 기사만 통과. 남의 글, 가십, 조롱, 칼럼은 뺀다. 답이 없으면 싣지 않고 다음 실행에서 다시 묻는다.
4. 중복 묶기(사람별, 7일 안): 같은 X 글 → 판정이 같은 주제라고 한 것 → 제목 핵심 단어가 절반 이상 겹치는 것 순으로 한 이야기로 묶는다. 화면에 나갈 대표 제목끼리 절반 이상 겹치면 마지막에 한 번 더 합친다.
5. 대표 고르기: 묶음마다 X 글과 제목들을 나란히 비교해, 제목만 읽어도 그 글의 내용을 알 수 있는 기사만 후보로 둔다(없으면 그 이야기는 싣지 않는다). 그 안에서 주요 언론 → X 글을 직접 건 기사 → 제목이 X를 언급한 기사 → 먼저 나온 기사. 재게재 사이트(Yahoo, MSN, NewsBreak 등)는 뒤로 민다.
   두 번째 기사는 4곳 이상이 보도했고, 글에 없는 내용(결과, 상대방 반응, 시장 영향, 사실 확인)을 더한 기사가 있을 때만. 나머지는 "외 N곳 보도"로 센다.

판정 기준을 바꾸면 `RULES`를 올린다. 모든 기사를 다시 판정한다. 기준값은 `us_exec/x_news.py`의 `SAME_DAYS`, `OVERLAP`, `SECOND_AT`. 묶음과 탈락 이유는 `python3 x_news.py --publish-only --inspect`로 본다.
