# 2026-12-25 claude: 행정부 보고서 초록 품질

`정책 → 미국 → 행정부` 의 PDF 초록 추출 규칙을 고쳤다.

- 소제목에 붙어 빠지던 첫 문장(CPI·고용·PPI·WASDE 등)을 살렸다.
- 안내문·각주가 초록으로 실리던 문서는 본문 요약으로 바꾸고, 문장 없이 표만 실은 통계(USGS 월간 광물 조사 등)는
  수록 표 제목을 싣는다. 화면에는 `수록 표 목록` 으로 표시된다.
- `reports.PARSER` 를 올리면 이미 읽은 PDF를 다시 읽고 번역도 다시 한다. 다시 읽지 못하면 이전 초록이 남는다.

규칙과 코드 위치: `New for anti/scripts/us_executive/README.md`, `us_exec/reports.py`.
