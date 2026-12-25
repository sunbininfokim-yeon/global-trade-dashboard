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

## 다음 단계: 장관·부장관 발언

X 게시물과 인터뷰는 아직 수집하지 않는다. 붙일 때는 같은 구조를 따른다. `config/officials.json` (부처 id, 직위, 이름, 공식 계정 URL, 재임 기간) → `us_exec/statements.py` → 부처 화면의 새 탭. 직위자는 바뀌므로 발언에는 게시 당시 직위를 함께 저장한다. 발언은 계속 쌓이고 검색이 필요하므로 이 단계부터 Supabase 표를 쓰는 편이 맞다.
