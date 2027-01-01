# 파이프라인 (자원 모니터 레이어)

```bash
pip install -r ../resource_monitor/requirements.txt
python3 build_pipelines.py --gas <GGIT 가스관.xlsx> --oil <GOIT 석유·NGL.xlsx> \
    --gas-gis <GGIT.gpkg> --oil-gis <GOIT.gpkg> --land <land10m.geojson>
python3 -B validate.py  # 자원 모니터 검토본과 국가 연결, 지도·화면 테스트
```

- 원본: Global Energy Monitor GGIT 2026년 10월판(엑셀·GeoPackage), GOIT 2026년 6월판 엑셀과 2026-07-21 GeoPackage. 엑셀의 Copyright 시트에서 CC BY 4.0을 확인한다(다르면 빌드가 멈춘다). 신청서로 받은 원본은 저장소에 넣지 않고 SHA-256만 `routes_v1.json`에 남긴다.
- 속성은 엑셀, 형상은 GeoPackage. `ProjectID`로 잇고 두 파일의 ID는 전부 일치했다. 형상이 없는 행은 목록에만 둔다. 선을 만들어 넣지 않는다.
- 석유 GIS(7월)에는 GEM이 6월 엑셀에서 고친 행이 3건 있다(`CORRECTED`: P6402 카자흐스탄 국내, P2224 이름, P1406). 이 행은 GIS 값을 쓴다. 가스는 두 파일이 완전히 같다.
- `routes_src.py`에서 지정한 구간별 원본 용량과 단위를 유지한다. 여러 값이 있는 노선은 각 구간을 따로 보여준다.
- `routes_v1.json`은 세계 지도용이며 국가별 파일은 `countries/<ISO3>.json`이다. 자원 모니터의 국가명 매핑과 색인을 읽어 검증한다.
- GEM 자료 사전 기준으로 GGIT very_low와 GOIT low는 직선·모식도다. 해당 행과 형상 누락 행은 국가 목록과 `route_review`에만 남긴다. `undrawn_ids`는 묶은 노선에서 생략된 구간이다.
- **GEM 구간의 `sea`는 우리가 계산한 추정이다**(`sea_basis: "estimate"`). GEM에는 육상·해저 항목이 없다. 선이 Natural Earth 1:10m 육지(퍼블릭 도메인, npm `world-atlas` 2.0.2 `land-10m`을 GeoJSON으로 변환) 밖을 지나는 구간이며 8km 미만은 무시한다. CPC(P0646)는 물러난 카스피해 해안에 걸려 육상으로 고정했다. 알려진 해저 길이와의 비교가 테스트에 있다. 화면에는 늘 '추정'을 붙인다.
- 해안선 파일은 도형이 스스로 겹치고 날짜변경선에서 접힌다. `geometry.py`의 `unwrap`과 구조 기준 보정을 빼면 북위 65~69도의 육지·바다가 뒤집힌다.
- 한국은 한국가스공사 배관망도에서 확인한 해저 표기를 유지한다.
- `shape_km`: 선의 길이가 출처의 길이와 3배 넘게 다른 행. 둘 다 보여 주고 고치지 않는다.
- 사건 기록(`risks_src.py`)은 편집 요약이다. 원문을 확인하지 못한 사건은 주석에만 두고 싣지 않는다.
- 이 폴더의 결과는 `public/data/resource_monitor/`에 두지 않는다(그쪽 `refresh.py`가 모르는 JSON을 보면 멈춘다).

## 한국 (`korea_v1.json`)

```bash
python3 build_korea.py   # korea_trace.json → public/data/pipelines/korea_v1.json
```

- GEM에는 한국 가스관이 없다. 한국가스공사 배관망도(2025-01-01 기준, 공공데이터포털 3047530, 이용허락범위 제한 없음) 그림을 따라 그렸다. **개략 경로이며 측량값이 아니다.** 그림 원본은 넣지 않고 추적한 화소 좌표만 `korea_trace.json`에 둔다(사용한 그림 1413×2000, SHA-256 `2d821fe5…b76a58`).
- 관리소 약 420곳을 읽어 잇고, 그 사이 검은 선(운영)과 파랑·초록 선(건설)을 화소로 추적했다. 원본에 겹쳐 눈으로 대조했다. 병행관은 한 줄이다. 그려진 가동망은 약 4,230 km로 공식 총연장 5,346 km보다 짧다.
- 좌표는 횡단 메르카토르(127.5E) 위 2차식으로 맞췄다. 그림의 해안선과 Natural Earth 해안선의 차이는 중앙값 1.9 km(75%가 4.7 km 이내), 이름이 같은 도시와의 차이는 중앙값 4.5 km(90%가 10 km 이내). 관리소 기호는 겹치지 않게 옮겨 그려져 있어 더 줄지 않는다. 제주는 별도 축척이라 따로 맞췄다(해안선 중앙값 0.8 km).
- 해저는 그림에 '해저배관'이라고 적힌 제덕~장목 구간뿐이다. 해안선으로 계산하지 않는다.
- 건설 구간의 길이와 연도는 그림의 표기다. 수원열병합은 숫자를 확실히 읽지 못해 비웠다. 관경·용량은 싣지 않는다.
