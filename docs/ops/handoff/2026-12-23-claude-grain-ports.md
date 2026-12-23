# 2026-12-23 · claude · 곡물을 밀·옥수수·대두로, 항구별로

- 벌크 `grain` 품목을 `wheat`·`corn`·`soybean`으로 나눴다(`parent: grain`). 해협 노출도(`cargo-exposure.js`)는 국내 소비량이 합계로만 있어 셋을 다시 `grain`으로 묶어 쓴다.
- 품목마다 `min_lane_t`(그리는 최소 물량), 분할마다 `min_t`(나누는 최소 물량)를 따로 둘 수 있다.
- 항구 비율 근거는 `port_splits[].basis_ko`. 가정이 많은 곳: 일본·한국·스페인·베트남·튀르키예·인도네시아 하역항, 호주 적재항, 미국의 작물·목적지별 배분.
- 수확철은 `crop_stages_v1.json`을 `harvest_regions`로 이어 표시한다. 달별 수출량은 아직 없다: 넣으려면 나라별 월간 수출 신고가 필요하다.
- `class_mix`가 있는 항구(이타키 등)는 PortWatch 선형 보정을 통째로 건너뛴다.
- 다음: 보크사이트(산둥 하역항).
