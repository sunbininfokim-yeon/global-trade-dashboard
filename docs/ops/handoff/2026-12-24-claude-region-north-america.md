# 북미(미국·캐나다·그린란드) 가동 상태·발전 연료 확인

브랜치 `claude/region-north-america-updates`. 결과는 `public/data/resource_monitor/updates/north_america.json` 하나에 있다. 화면 연결, 병합, 배포는 하지 않았다.

## 확인한 것

- 금속 광산·제련소 43곳(미국 22, 캐나다 21) 모두 가동. 미국은 광산안전청(MSHA)의 등록 상태와 2026년 3분기 근로시간 10만 시간 이상, 캐나다는 천연자원부 지도 900A 75판의 "2025년 중 생산한 시설"이 근거다. 캐나다의 `status_as_of` 2025-12는 이 연도 기준을 뜻한다.
- 발전소 285곳. 미국은 EIA-860M 2026년 11월, 캐나다는 2024년 온실가스 배출 보고가 근거다.
  - 폐쇄 4곳: Bayboro(2026-11), Parlin·J Robert Massengale·Ty Cooke(2023-10).
  - 장기 정지 4곳: Sandy Creek, Middletown, Silver Bay, Los Angeles Refinery Wilmington. EIA가 다음 해에도 복귀 예정이 없다고 적었다.
  - Sabine은 5호기만 가동한다. 1·3·4호기는 2026년 10월에 폐쇄됐다.
- "위치 검토" 표시 4곳 중 Silas Ray, Laredo, Cardinal은 공식 좌표와 같다. 지도 경계가 거칠어 생긴 표시다. Lake Superior는 확인하지 못했다.
- 발전 연료: 캐나다 석탄·천연가스·석유 2020~2025년(통계청), 미국 석유 2023~2025년(EIA). 단위는 원문 그대로다. 캐나다 가스는 천 m³, 석유는 kL, 미국 석유는 천 배럴이다.
- `check` 객체는 형식에 더한 항목이다. 공식 번호·이름, 좌표 차이, EIA 연료 코드, 판단 근거를 담는다.

## 매장량·자원량

37곳에 305건을 넣었다. 기준일은 대부분 2025-12다. Pogo는 2026-03, Lamaque는 2025-09, North American Lithium은 2026-06이다.

- 고른 기준: 이미 확인한 30곳에, 상장 대형·중견 생산자가 운영하고 공시 원문을 열 수 있는 큰 광산 13곳을 더했다. 기존 시설 ID와 이름·위치가 정부 자료(MSHA 또는 지도 900A)와 맞고 소유주도 맞는 곳만 넣었다.
- 더한 13곳: Safford, Wharf, Macassa, Casa Berardi, Keno Hill, Lamaque, Red Lake, North American Lithium, Raglan, Kidd Creek, Rainy River, New Afton, Seabee. 지도 900A는 Rainy River와 New Afton의 소유주를 New Gold로 적었고, 2026년에 Coeur가 New Gold를 인수했다.
- 자원량에 매장량이 들어 있는지는 회사마다 다르다. 설명에 "매장량을 뺀" 또는 "매장량이 포함된"으로 적었다. 두 값을 더하지 않는다. Bingham Canyon과 North American Lithium은 원문 표에 표시가 없어 단정하지 않았다.
- 금속량이 회수 가능 기준인 곳은 Morenci, Safford, Bingham Canyon, Red Dog, Highland Valley Copper다. 나머지는 함유 금속량이다. Cortez와 Turquoise Ridge는 Barrick 지분 61.5% 몫이다.
- Mountain Pass 10-K는 1.96백만 쇼트톤을 본문에서는 REO, 매장량 표에서는 정광 무게로 적어 서로 다르다. 그래서 광석량과 품위만 넣었다.
- 넣지 않은 곳: Ray와 Stillwater는 원문 미확인, Twin Creeks는 Turquoise Ridge에 합쳐짐. Trail·Kitimat·Alma는 제련소다.

### 더 필요한 호스트와 남은 큰 광산

아래 광산은 중요하지만 회사 자료 사이트가 허용 목록에 없거나 막혀 있다. 모두 넣으면 50곳을 넘으므로 진행하지 않았다.

| 광산 | 회사 | 필요한 자료 |
|---|---|---|
| Brucejack, Red Chris | Newmont | 2025 Form 10-K 매장량 표(ASX에 올라온 연차보고서에는 광산별 표가 없음) |
| Voisey's Bay, Thompson, Sudbury | Vale | Form 20-F 매장량 표 |
| Côté | IAMGOLD | 연차 정보 서식(AIF) |
| Island Gold·Magino, Young-Davidson | Alamos Gold | AIF |
| Mount Milligan | Centerra Gold | AIF |
| Copper Mountain, Lalor | Hudbay | AIF |
| Gibraltar | Taseko | AIF |
| Stillwater, East Boulder | Sibanye-Stillwater | 매장량 보고서(JSE 사이트가 자동 접속을 막음) |

Bagdad, Sierrita, Chino는 자료가 있으나 시설 목록에 ID가 없다. Climax는 목록의 광종이 구리·주석으로 되어 있어 몰리브덴 값을 연결하지 않았다. Tyrone은 매장량과 근로시간이 작아 뺐다.

## 확인하지 못한 것

- 생산량은 43곳 중 36곳을 회사 보고서의 표에서 옮겼다(후속 PR 두 건). 아래 값은 연간 광산 전체 값과 다르므로 그대로 비교하지 않는다.
  - Morenci는 Freeport 지분 72%분, Cortez와 Turquoise Ridge는 Barrick 지분 61.5%분이다.
  - Canadian Malartic 2023년은 3월 30일까지 Agnico Eagle 지분 50%분만 들어 있다.
  - Cripple Creek & Victor 2025년은 SSR Mining이 인수한 2월 28일 이후분이다.
  - Pogo는 7월~다음 해 6월 회계연도의 회수량이다. LaRonde는 LaRonde Zone 5를 합친 값이다.
- 생산량이 없는 7곳: Raglan·Kidd Creek·Rainy River·New Afton(이유는 `not_confirmed`), Ray(광산별 수치 없음), Twin Creeks(Turquoise Ridge 단지에 합쳐짐), Stillwater(회사 원문이 있는 JSE 사이트가 자동 접속을 막음. 검색에서는 East Boulder와 합친 값만 보임).
- SEC는 자동 접속에 연락처를 요구해 쓰지 않았다. 같은 보고서를 회사 자료 사이트와 호주거래소(ASX)에서 받았다.
- 석탄 발전소 5곳(James E. Rogers, Big Bend, Belews Creek, Brunner Island, Cope)은 EIA가 주 연료를 천연가스로 적고 있다. 석탄 병용 여부는 확인이 필요하다.
- 온타리오 전력 운영기관(IESO)의 2026-12-24 보고에는 건설 중으로 적힌 Hydrogen Ready Power Plant와 East Windsor 증설분이 올라 있다. 이용 조건과 상업 가동일을 확인하지 못해 파일에 넣지 않았다.
- 그린란드의 기존 시설은 Isua 하나이며 상태를 확인하지 못했다.

## 공통 작업에서 처리할 것

- 합친 뒤 `updates.py --write`로 `updates/index.json`을 다시 만든다. 이 PR에는 넣지 않아 `test_updates`의 집계 비교가 그때까지 어긋난다.
- 매장량의 `thousand short tons`, `million short tons`, `short tons`, `kt Li2O` 단위는 화면 이름표가 없어 영어로 나온다.
- `updates/*.json`은 `build.encode()`와 같은 한 줄 JSON이어야 한다. 줄을 나누면 `test_shards`가 실패한다. 다른 지역 파일도 같다.
- `validate.py --cache`와 `refresh.py`는 `updates/` 파일을 모르는 파일로 보고 멈춘다. `port_cargo.json`처럼 예외로 두어야 한다.
- 원본을 받는 스크립트는 넣지 않았다. 갱신할 때는 위 출처를 다시 대조한다.
