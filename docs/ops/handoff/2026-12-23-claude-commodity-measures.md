# 2026-12-23 · claude · 생산 조절 조치 엔진

**사용자 지시:** 정식 규제가 아니어도 안전·환경 등을 명분으로 생산량을 조절하는 국가별·부처별 행정명령을 확인하고, 엔진으로 만들어 붙인다. 보도는 보조, 원문 확인 시 공식.

- 엔진·원본: `New for anti/scripts/commodity_measures/` (README에 원칙과 한계)
- 카드: `New for anti/commodity-measures.{js,css}`, `trade.js`의 국가 화면과 품목 화면에서 각각 호출
- 갱신: `commodity_reports.yml`이 보고서 빌드 직후 함께 갱신
- 뉴스 피드 2개 추가: `gn_china_output_control`, `gn_mine_suspension`
- 사용자 제공 목록 중 HBA는 가격 고시라 뺐다 (`CoalPrices` 카드에 있음). 반내권은 명령이 아닌 기조라 초과생산 단속 설명에 담았다.

**남은 일**
- 조치 17건의 정부 원문 대조 후 `official`로 승격 (필요 도메인은 #1433 README)
- 다른 국가 확대: 이번 원본은 중국·인도네시아·호주·칠레·콩고민주공화국뿐이다
- 형석·미얀마 주석은 근거가 약하거나 대시보드 품목이 아니어서 넣지 않았다
- 배포 후 실제 화면 확인
