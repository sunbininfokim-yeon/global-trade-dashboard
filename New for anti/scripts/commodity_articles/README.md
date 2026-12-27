# Commodity articles — 공용 기사 묶음

무역 화면과 자원 모니터가 같은 기사를 쓰게 하는 합치기 단계다. **여기서는 수집하지 않는다.**

| 입력 | 수집하는 곳 |
|---|---|
| `commodity_reports_v1.json` | `scripts/commodity_reports` (기관 보고서, 뉴스) |
| `facility_news_v1.json` | `scripts/facility_news` (시설에 연결된 뉴스) |
| `resource_news_v1.json` | 사람이 고른 시장 기사 |
| `commodity_measures_v1.json` | `scripts/commodity_measures` (정부 조치 이력) |
| `export_controls/*.json` | 수출통제 모니터의 정리된 조치 |

출력은 `commodity_articles_v1.json`, 화면은 `commodity-articles.js`(자원 모니터 우측 대시보드)다.
정리된 수출통제 조치(`export_controls/*.json`)는 사건으로 넣고 관련 뉴스를 그 아래 묶는다(2026-12-26 사용자 지시). 규제기관 공고 목록(`boards`)은 넣지 않는다. 메뉴가 없는 품목(안티모니, 텅스텐, 합금철, 해바라기 등)은 우측의 「전체 품목」에서 본다. 새 소스는 위 수집기에 추가하고, 화면이 뉴스 파일을 따로 읽지 않게 한다.

## 분류

1. **종류** (`classify.py`): 수급 이슈, 전망, 현황, 시황, 기타. 정기 보고서와 표현이 뚜렷한 전망·현황은 규칙이 정하고 나머지는 Gemini가 정한다.
2. **세부 항목** (`events.py`, 수급 이슈만): 원인, 조치 종류, 진행 단계, 제목에 적힌 규모. 수급과 무관하면 기타로 보낸다.
3. **사건 묶기**: 새 사건이 생기면 "같은 사건끼리 합치라"고 한 번 더 묻는다. 품목과 국가가 겹칠 때만 합친다. 일주일에 한 번은 살아 있는 사건 전부를 다시 비교해 갈라진 조각을 모은다(`swept`).

공급 방향은 조치 종류에서 규칙으로 계산하고(`effects_of`), 중요도도 규칙이다(`score`). Gemini에게 맡기지 않는다.
규모는 제목에 그대로 있는 글자만 쓴다. 한 제목은 한 번만 묻고 답은 출력 파일에 남긴다.

## 정확도 (2026-12-26)

정답은 Claude가 제목만 보고 달았고 **사람 검수 전**이다.

| 항목 | 결과 |
|---|---|
| 종류 (처음 보는 제목 130건) | 규칙만 72%, 규칙+Gemini 89% |
| 수급 무관 거르기 | 46/47 |
| 원인 / 조치 종류 / 단계 | 33/36, 32/36, 32/36 |
| 사건 묶기 | 잘못 합친 쌍 0, 묶은 쌍은 실행에 따라 51쌍 중 22~44 |

세부 항목은 같은 정답지를 보며 지시문을 고쳤으므로 새 제목에서는 더 낮을 수 있다.

## 비용

`budget.py`가 월 사용량을 출력 파일의 `usage`에 적고 **500원에 닿으면 그달은 규칙만 쓴다**. 단가와 환율은 어림값이다.
번역용 Gemini(`commodity_reports`, `facility_news`)와 채점(`evaluate`)은 이 장부에 들어가지 않는다.
제목이 25건 넘게 쌓이지 않으면 하루 두 번(05:40, 17:40 KST)만 묻는다.

```bash
python3 -m unittest discover -s tests
python3 build.py            # 키가 없으면 규칙의 추정값을 쓴다
```

수집 없이 채점과 재빌드만: `Commodity Reports Intel`을 `articles_only`로 수동 실행.
