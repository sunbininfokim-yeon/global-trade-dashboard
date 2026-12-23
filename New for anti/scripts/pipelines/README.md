# 파이프라인 (자원 모니터 레이어)

```bash
python3 build_pipelines.py --gas <GGIT 가스관.xlsx> --oil <GOIT 석유·NGL.xlsx>
python3 -m unittest discover -s tests
```

- 원본: Global Energy Monitor GGIT 2026년 10월판, GOIT 2026년 6월판. 두 파일의 Copyright 시트에서 CC BY 4.0을 확인했다(빌드도 확인하고, 다르면 멈춘다). 신청서로 받은 원본은 저장소에 넣지 않고 SHA-256만 `routes_v1.json`에 남긴다.
- **엑셀에는 노선 좌표가 없다.** `routes_src.py`의 64개 노선은 주요 경유지를 이어 직접 그린 개략 경로이며 `geometry: "schematic"`으로 표시한다. GEM GIS(GeoPackage·GeoJSON)를 받으면 `ProjectID`로 바꿔 넣는다.
- 경유지 좌표: GeoNames(CC BY 4.0, npm `all-the-cities` 추출본) → `places.json`. 없는 곳과 바다 지점은 직접 찍었다(`MANUAL`, 좌표 배열).
- 용량은 원본 값. 합계는 `cap`에 적은 같은 구간의 나란한 관만 더한다. 이어지는 구간은 더하지 않는다. 그린스트림(P0439)은 원본 값이 의심돼 표시만 하고 굵기에 쓰지 않는다.
- 목록(`countries/<ISO3>.json`)은 취소·보류를 뺀 전체 행. 해저·육상 구분 필드는 원본에 없어 개략 경로에만 있다.
- 사건 기록(`risks_src.py`)은 편집 요약이다. 원문을 확인하지 못한 사건은 주석에만 두고 싣지 않는다.
- 이 폴더의 결과는 `public/data/resource_monitor/`에 두지 않는다(그쪽 `refresh.py`가 모르는 JSON을 보면 멈춘다).
