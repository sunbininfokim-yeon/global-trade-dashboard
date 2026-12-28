# 인수인계 2026-12-24 — claude: 정책 › 미국 › 행정부 부처별 보고서·정책 영향

## 요약

행정부 화면을 부처 17곳(대통령실, USTR, 내각 15개 부처) 보드로 바꿨다. 부처마다
보고서(분류·초록·원문 링크), 백악관 지시, 연방관보 규제, 의회 법안·법률, 예산을 묶는다.
행정명령 상세 화면에는 부처별 영향과 그 명령을 인용한 규제를 붙였다.

## 바뀐 것

| 파일 | 내용 |
| --- | --- |
| `New for anti/scripts/us_executive/` (신규) | 수집 엔진 5개 + 번역. 규칙과 출처 추가 방법은 그 안의 README |
| `New for anti/public/data/us_executive/` (신규) | 화면이 읽는 JSON. 봇이 커밋한다 |
| `New for anti/policy-executive/` (신규) | 화면 모듈. `policy.js` 가 붙인다 |
| `New for anti/policy.js` | `executive` 보드, `/policy/us/department/<id>`, 기관·행정명령 화면 연결 |
| `.github/workflows/us_executive_refresh.yml` (신규) | 하루 두 번. `deploy.yml` 의 연쇄 목록에도 추가 |

Supabase 는 `bills` 표를 읽기만 한다. 스키마 변경 없음.

## 중심 분야 (같은 날 추가)

사용자 지시로 광산·핵심광물, 재무, 농무, USTR 을 화면 맨 위에 두고 세부 주제로 나눴다. 주제 규칙은
`config/focus.json`, 광산은 여러 부처를 묶은 별도 화면(`/policy/us/department/mining`)이다.
출처마다 마지막 수집 결과(정상·실패)가 화면에 나온다. 해외농업국(FAS) 목록 페이지는 자동 접근을 거부해
월간 PDF 의 최신호만 싣고, 광산안전보건청(MSHA)은 접속이 들쭉날쭉해 실패로 표시될 수 있다.

## 알아 둘 것

- 부처 연결에는 원문 근거 문장이 있어야 하고, 규제는 제목·초록이 명령 번호를 인용할 때만 잇는다.
- commerce.gov, state.gov, ed.gov, huduser.gov, hudoig.gov, oig.ed.gov, oversight.gov 는 자동 접근을 거부한다.
  우회하지 않았다. 국무부·교육부·주택도시개발부는 GAO, 하원 의회기록, ERIC, HUD 자료실, `pinned` 로 채운다.
- 2026년 1월분까지 소급했다. 단, 매일 여러 건 나오는 CDC MMWR 과 EIA Today in Energy 는 최신분만 쌓는다.
- 국방전략·국가안보전략·예산안 같은 대표 보고서 일부는 `config/report_sources.json` 의 `pinned` 에
  URL 을 직접 넣었다. 새 판이 나오면 한 줄 추가해야 한다.
- 한국어 번역은 회당 최대 360건씩 채운다. 안 된 항목은 영어로 보인다.

## 남은 일

- 장관·부장관 X 계정과 언론 인터뷰 칸 (사용자 요청의 "차후" 부분). 설계 메모는 README 끝.
