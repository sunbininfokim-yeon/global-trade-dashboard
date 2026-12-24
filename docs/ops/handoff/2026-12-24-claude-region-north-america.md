# 북미(미국·캐나다·그린란드) 가동 상태·발전 연료 확인

브랜치 `claude/region-north-america-updates`. 결과는 `public/data/resource_monitor/updates/north_america.json` 하나에 있다. 화면 연결, 병합, 배포는 하지 않았다.

## 확인한 것

- 금속 광산·제련소 30곳(미국 20, 캐나다 10) 모두 가동. 미국은 광산안전청(MSHA)의 등록 상태와 2026년 3분기 근로시간 10만 시간 이상, 캐나다는 천연자원부 지도 900A 75판의 "2025년 중 생산한 시설"이 근거다. 캐나다의 `status_as_of` 2025-12는 이 연도 기준을 뜻한다.
- 발전소 285곳. 미국은 EIA-860M 2026년 11월, 캐나다는 2024년 온실가스 배출 보고가 근거다.
  - 폐쇄 4곳: Bayboro(2026-11), Parlin·J Robert Massengale·Ty Cooke(2023-10).
  - 장기 정지 4곳: Sandy Creek, Middletown, Silver Bay, Los Angeles Refinery Wilmington. EIA가 다음 해에도 복귀 예정이 없다고 적었다.
  - Sabine은 5호기만 가동한다. 1·3·4호기는 2026년 10월에 폐쇄됐다.
- "위치 검토" 표시 4곳 중 Silas Ray, Laredo, Cardinal은 공식 좌표와 같다. 지도 경계가 거칠어 생긴 표시다. Lake Superior는 확인하지 못했다.
- 발전 연료: 캐나다 석탄·천연가스·석유 2020~2025년(통계청), 미국 석유 2023~2025년(EIA). 단위는 원문 그대로다. 캐나다 가스는 천 m³, 석유는 kL, 미국 석유는 천 배럴이다.
- `check` 객체는 형식에 더한 항목이다. 공식 번호·이름, 좌표 차이, EIA 연료 코드, 판단 근거를 담는다.

## 확인하지 못한 것

- 생산량은 30곳 중 27곳을 회사 보고서의 표에서 옮겼다(후속 PR 두 건). 아래 값은 연간 광산 전체 값과 다르므로 그대로 비교하지 않는다.
  - Morenci는 Freeport 지분 72%분, Cortez와 Turquoise Ridge는 Barrick 지분 61.5%분이다.
  - Canadian Malartic 2023년은 3월 30일까지 Agnico Eagle 지분 50%분만 들어 있다.
  - Cripple Creek & Victor 2025년은 SSR Mining이 인수한 2월 28일 이후분이다.
  - Pogo는 7월~다음 해 6월 회계연도의 회수량이다. LaRonde는 LaRonde Zone 5를 합친 값이다.
- 생산량이 없는 3곳: Ray(광산별 수치 없음), Twin Creeks(Turquoise Ridge 단지에 합쳐짐), Stillwater(회사 원문이 있는 JSE 사이트가 자동 접속을 막음. 검색에서는 East Boulder와 합친 값만 보임).
- SEC는 자동 접속에 연락처를 요구해 쓰지 않았다. 같은 보고서를 회사 자료 사이트와 호주거래소(ASX)에서 받았다.
- 석탄 발전소 5곳(James E. Rogers, Big Bend, Belews Creek, Brunner Island, Cope)은 EIA가 주 연료를 천연가스로 적고 있다. 석탄 병용 여부는 확인이 필요하다.
- 온타리오 전력 운영기관(IESO)의 2026-12-24 보고에는 건설 중으로 적힌 Hydrogen Ready Power Plant와 East Windsor 증설분이 올라 있다. 이용 조건과 상업 가동일을 확인하지 못해 파일에 넣지 않았다.
- 그린란드의 기존 시설은 Isua 하나이며 상태를 확인하지 못했다.

## 공통 작업에서 처리할 것

- `updates/*.json`은 `build.encode()`와 같은 한 줄 JSON이어야 한다. 줄을 나누면 `test_shards`가 실패한다. 다른 지역 파일도 같다.
- `validate.py --cache`와 `refresh.py`는 `updates/` 파일을 모르는 파일로 보고 멈춘다. `port_cargo.json`처럼 예외로 두어야 한다.
- 원본을 받는 스크립트는 넣지 않았다. 갱신할 때는 위 출처를 다시 대조한다.
