# 파이프라인 (자원 모니터 레이어)

```bash
pip install openpyxl pyogrio shapely
python3 build_pipelines.py --gas <GGIT 가스관.xlsx> --oil <GOIT 석유·NGL.xlsx> \
    --gas-gis <GGIT.gpkg> --oil-gis <GOIT.gpkg> --land <land10m.geojson>
python3 -m unittest discover -s tests
```

- 원본: Global Energy Monitor GGIT 2026년 10월판(엑셀·GeoPackage), GOIT 2026년 6월판 엑셀과 2026-07-21 GeoPackage. 엑셀의 Copyright 시트에서 CC BY 4.0을 확인한다(다르면 빌드가 멈춘다). 신청서로 받은 원본은 저장소에 넣지 않고 SHA-256만 `routes_v1.json`에 남긴다.
- 속성은 엑셀, 형상은 GeoPackage. `ProjectID`로 잇고 두 파일의 ID는 전부 일치했다. 형상이 없는 행은 목록에만 둔다. 선을 만들어 넣지 않는다.
- 석유 GIS(7월)에는 GEM이 6월 엑셀에서 고친 행이 3건 있다(`CORRECTED`: P6402 카자흐스탄 국내, P2224 이름, P1406). 이 행은 GIS 값을 쓴다. 가스는 두 파일이 완전히 같다.
- `routes_src.py`: 이름을 붙인 64개 노선. 여러 구간을 묶고, 용량은 `cap`에 적은 나란한 관만 더한다. 그린스트림(P0439)은 원본 값이 의심돼 표시만 하고 굵기에 쓰지 않는다.
- `routes_v1.json`은 세계 화면용(64개 + 국경을 넘거나 하루 40만 배럴 상당 이상인 노선), `countries/<ISO3>.json`은 그 나라의 전체 행과 선. 취소·보류는 뺐다.
- **해저 구간은 출처 값이 아니다.** 선이 Natural Earth 1:10m 육지(퍼블릭 도메인, npm `world-atlas` 2.0.2 `land-10m`을 GeoJSON으로 변환) 밖을 지나는 구간을 계산했다. 8km 미만은 무시하고, 직선·모식도 등급은 판정하지 않는다. CPC(P0646)는 물러난 카스피해 해안에 걸려 육상으로 고정했다. 알려진 해저 길이와의 비교가 테스트에 있다.
- 해안선 파일은 도형이 스스로 겹치고 날짜변경선에서 접힌다. `geometry.py`의 `unwrap`과 구조 기준 보정을 빼면 북위 65~69도의 육지·바다가 뒤집힌다.
- `shape_km`: 선의 길이가 출처의 길이와 3배 넘게 다른 행. 둘 다 보여 주고 고치지 않는다.
- 사건 기록(`risks_src.py`)은 편집 요약이다. 원문을 확인하지 못한 사건은 주석에만 두고 싣지 않는다.
- 이 폴더의 결과는 `public/data/resource_monitor/`에 두지 않는다(그쪽 `refresh.py`가 모르는 JSON을 보면 멈춘다).
