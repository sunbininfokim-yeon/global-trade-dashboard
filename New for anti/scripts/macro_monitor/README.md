# Macro Monitor

작황 모니터 같은 **지도 → 국가 → 지표 칩 → 시계열** 플로우.
좌우 대시보드 없음. 지도는 배경으로 유지.

## 양식 (미국 기준 통일)

**정본:** [`KIT_TEMPLATE.md`](./KIT_TEMPLATE.md) · 벤치마크 [`US_MACRO_KIT.md`](./US_MACRO_KIT.md)

6탭 고정: `liquidity` → `rates` → `fx` → `equity` → `growth` → `inflation`  
헤드라인 6 · 한계 3(+지정학 시 4) · 공통 `m2/m3_vs_2019`

## 풀 키트: US · JP · UK · CN · EZ · RU · HK · SG · ZA · IN · KR · CA · AU · CH · BR · VN · KZ · TW

- [`TW_MACRO_KIT.md`](./TW_MACRO_KIT.md) — 반도체 · 생보 환헤지 · USD/TWD · 수출주문
- **API:** [`DATA_SOURCES.md`](./DATA_SOURCES.md) · **refresh:** [`REFRESH_TIERS.md`](./REFRESH_TIERS.md)
- **Claude UI handoff:** [`CLAUDE_UI_HANDOFF.md`](./CLAUDE_UI_HANDOFF.md)

## 실행

```bash
cd "New for anti/scripts/macro_monitor"
python3 -m unittest discover -s tests -v
python3 build_macro_monitor.py --print-stats          # fixture only
python3 build_macro_monitor.py --live --print-stats   # Yahoo + Worker FRED/BOK overlay
# → ../../public/data/macro_monitor_v1.json

# Japan growth: official ESRI + BOJ snapshot, then run build_macro_monitor.py
python3 build_japan_growth_snapshot.py
```

실데이터 범위: [`LIVE_DATA.md`](./LIVE_DATA.md)

## 미국 CPI 관계 표본외 재검증

`build_us_cpi_forward_validation.py`는 기존 자동차·외부입력 설정의 6개 경로를
연구용으로 다시 채점한다. 관계맵의 공식 산식은 예측 검정에 넣지 않는다.
기본 학습 마감은 2026-07이며 그 뒤의 발표월을 순서대로 채점한다.

```bash
# BLS 이력을 갱신한 뒤 같은 디렉터리에서 실행
python3 build_us_cpi_forward_validation.py --out /tmp/us-cpi-forward-validation.json
# 네트워크 없이 기존 BLS 이력으로 자동차 4개 경로만 재검증
python3 build_us_cpi_forward_validation.py --vehicle-only
```

- 런타임은 Python 3.9+와 NumPy·SciPy·statsmodels. 항공유는 EIA 공식 월별 표를 우선 읽고, 접근 실패 시 FRED 월별 CSV를 사용한다. 외부 계열과 BLS 이력에 없는 항공료 CPI는 공개 FRED CSV에서 읽으므로 별도 키는 필요 없다.
- 기준모델은 대상 SA MoM의 직전월 값과 기존 통제변수, 확장모델은 여기에 사전 지정한 시차 전체를 추가한다. 외부입력 모델에는 달력 월 효과를 넣는다. 두 모델에 같은 학습월과 채점월을 쓰고, 채점 결과를 보고 시차를 골라 바꾸지 않는다.
- `lag_diagnostics`는 학습 마감일(기본 7월)까지의 과거만 사용해 시차별 후보를 비교한다. 기본 72개월 이상을 학습한 뒤 한 달씩 순차 검증하며, 모든 시차가 같은 검증월을 쓰고 검증월이 24개 이상일 때 RMSE가 가장 낮은 시차를 선택한다. 식품처럼 여러 입력을 묶는 경로는 동일 시차로 함께 검사하므로 요인별 최적 시차는 아니다.
- 선택한 시차 하나만 사용해 마감 전 자료로 다시 적합하고, 마감 후 오차를 별도로 기록한다. 과거 두 구간(2021년까지, 2022년부터)의 최우수 시차 및 순차 적합 계수의 양수 비율은 재현성 참고용이다. 독립적인 유의성 검정이나 단계 판정으로 해석하지 않는다. 식품과 항공료의 당월 모형은 관측 가능한 에너지만 추가한 별도 진단이다.
- 당월 EIA 항공유·브렌트는 나우캐스트 입력으로만 분류한다. PPI·산업생산은 최소 1개월 시차를 둔다. 날짜별 발표 가능 여부와 최초 발표본을 복원한 검증은 아니므로 후보를 자동 승격하지 않는다.
- 전월이 빠졌으면 MoM을 계산하지 않는다. 시차 입력이 하나라도 빠지면 그 달은 채점하지 않고 누락된 계열과 기준월을 남긴다. `--through YYYY-MM`으로 예상 기준월의 BLS 이력 존재 범위를 검사할 수 있다. 기본 실행은 누락도 포함해 결과를 쓰고, `--require-complete`는 채점 공백이 하나라도 있으면 기존 결과 파일을 보존하고 종료 코드 2를 낸다. 알려진 2025-10 관측 공백이 포함된 검증에서는 이 옵션을 정기 잡의 성공 조건으로 쓰지 않는다.
- 정기 작업에 붙일 때는 CPI 이력 갱신 뒤 실행하고 결과를 CI 아티팩트 한 개로 보관한다. 기존 기여도·관계맵·공개 JSON은 그대로 유지한다. 이 명령 자체는 예약을 등록하지 않는다.

### 미국 CPI 검토 화면 인수

`python3 build_us_cpi_watch.py`는 오른쪽 검토 칸과 순위 그림에 쓸 별도 JSON을
표준출력으로 생성한다. `--offline`은 외부 수집 없이 계약을 확인하는 옵션이다.
메인 화면과 정기 배포에는 아직 연결하지 않았다.

- 본문 순위는 `movers.mom` 또는 `movers.yoy`를 0선 중심 가로 막대로 그린다. 공통 절댓값 눈금은 `max_abs_pct`. 상승 3·하락 3 중 관측된 것만 그리고, 빈 자리를 작은 상승값으로 채우지 않는다. 현재 순위 범위는 대시보드 추적 항목이며 전체 CPI 구성품이나 가중 기여도 순위가 아니다. 기존 기여도 탭은 유지하고 선택 기준월 또는 MoM/YoY를 바꿀 때 대상 자료가 없으면 이전 값으로 채우지 않는다.
- 기존 CPI 관계 본문에는 `internal_pathways`를 사용한다. 선택 항목 ID가 `source_ids` 또는 `target_ids`에 있는 경우만 붙이고, 공통 요인·측정상 연결을 인과 방향으로 그리지 않는다.
- Claude UI 연결 지점은 `macro.js`의 `mmMoversView`와 오른쪽 `mmNewsRail` 분기다. 미국 CPI 화면에 한해 우측 상단에 ‘다음 발표에서 볼 외부 가격’을 두고 관련 뉴스는 그 아래에 둔다. `external_prices[].item_ids`와 선택 항목을 대조한다. 헤드라인에서는 관심 경로 목록을 볼 수 있게 하고, 임차료나 OER 선택 시 Zillow를 우선 표시한다. 데이터 기준월과 CPI 기준월을 따로 적는다.
- Zillow만 관측값을 공급하고 나머지는 출처 링크로 보낸다. 숫자는 `observation.status == "observed"`일 때만 표시한다. Zillow는 시장 임대료 참고이지 CPI 입력·기여도가 아니며, 정확한 발표일은 이 CSV에 없다. Zillow 공개 재배포 조건은 UI 배포 전에 확인한다.
- Zillow 진단은 최신 개정 이력으로 CPI 주거 임차료 SA MoM을 대상으로 한 탐색이다. 1~12개월 시차 중 최대값인 12개월이 선택되더라도 ‘12개월 뒤 전이’라고 표시하지 않는다. 진단 수치와 예측은 UI 기본 카드에 쓰지 않는다.

### 비식료 CPI 주간 및 발표 D-3 운영 인수 (#1149)

**내부 파급 감시는 순위에서 독립한다.** 월간 BLS 이력이 갱신되면
`python3 -B build_us_cpi_internal_watch.py --out ../../public/data/us_cpi_internal_watch_v1.json`을 실행한다.
외부 시세·캘린더·TOP3·추가 Python 패키지 없이 실행되며
`--month YYYY-MM`으로 당시까지의 월만 선택할 수 있다(최신 개정본). 주간 JSON에도 동일한
`internal_monitor`가 들어간다. 본문 기본 보기는 전체 감시 결과이고, 칩 클릭은 필터일 뿐이다.
모든 저장된 SA 계열의 전월비를 자기 과거 36개월 P90과 비교(최소 유효 24개월).
이력이 없는 경로 구성은 missing_ids에 남기고 추정하지 않는다. 자동차만 단계 규칙을 갖고,
그 밖의 공통요인·측정 관계는 파급 신호가 아니다. 차량 상태의 `check_next`는 관찰 대상이지 전망이 아니다.
vehicle_replay는 미래 3개월이 모두 관측된 과거 월에서 [조건 충족 결과 건수, 평가 가능 월수]를
집계한다. 신차: 중고차·부품·정비 중 2개 이상이 이후 3개월 평균 양수이며 직전 3개월보다 빨라졌는지,
비교군은 신차 비급등 월. 잔류 압력: 보험료 이후 3개월 평균 MoM이 직전 3개월보다 낮아졌는지,
비교군은 다른 보험료 급등 월. 겹치는 월·개정 이력을 사용한 기술통계이며 인과·예측 확률이 아니다.

Claude 운영 연결: `.github/workflows/us_public_series_refresh.yml`의 기존
`python build_us_cpi_api_history.py` 호출을 아래 명령 묶음으로 교체한다.
이미 설정된 `BLS_API_KEY` 외에 새 등록·시크릿은 없다.

```bash
if python build_us_cpi_api_history.py; then
  python -B build_us_cpi_internal_watch.py --out ../../public/data/us_cpi_internal_watch_v1.json ||
    echo "::warning::US CPI internal watch refresh failed; prior snapshot preserved"
else
  echo "::warning::BLS history refresh failed; skipping internal watch"
fi
```

기존 `git add` 목록에 `New for anti/public/data/us_cpi_internal_watch_v1.json`을 추가하되
최초 생성이 실패할 때 없는 파일을 일괄 stage하지 않도록 파일 존재를 가드한다.
이 작업은 기존 갱신과 같은 커밋/경합 재시도를 사용한다. 스냅샷은 새 월 또는 실제 데이터 개정 시에만 변경되며,
더 오래된 기준월로 역행하지 않는다. 미국 CPI 본문은 이 독립 파일을 우선 사용하고, 선택 중인 발표월과
`reference_period`가 일치하는 경우에만 판정을 표시한다. 우측 외부 가격 실행 실패와 무관하다.

운영 명령은 위의 연구용 미리보기 대신 아래 하나를 쓴다. API 키·LLM·주간 재학습 없이
기존 본문 데이터와 외부 시세를 한 JSON으로 조립한다. 공용 UI/Actions는 Claude 소유이며 이 PR에서 활성화하지 않는다.

```bash
cd "New for anti/scripts/macro_monitor"
python3 -B refresh_us_cpi_watch.py --out ../../public/data/us_cpi_watch_v1.json
```

- Actions: 매일 UTC 21:17 (`17 21 * * *`) 위 명령 실행. 실제 수집은 미국 동부 금요일과 공식 발표 D-3~D-1에만 한다(기타 날짜는 캘린더만 확인). 수동 실행은 `--force`. CPI 기존 Python 의존성을 설치하고 성공한 경우에만 변경된 파일 하나를 게시한다. 동시 실행은 직렬화한다. 실패·예약일 아님은 기존 파일을 보존한다.
- 기간은 BLS 일정의 **Reference Month**에서 읽는다. HTML이 실패하면 BLS iCalendar에서 기준월·시각이 명시된 CPI 일정만 읽는다. 두 경로가 모두 실패하면 Actions 경고를 남기고 출처 확인일로부터 21일간만 `config/cpi_release_fallback_reviewed.json`을 사용한다. 만료 시 일정을 추측하지 않고 실패한다. 현 배포 실행 환경에서 iCalendar 원문 접근은 별도 확인이 필요하다.
- 공개 가능한 관측만 기존 출력 파일의 `pre_release_archive`에 기준월·소스별로 남긴다. 최근 최대 4개 관측월의 첫 알림과 마지막 유효 관측을 보존하며, 원시 응답이나 새 저장장치는 필요 없다. 11월 휘발유는 2026-12-01 실제 수집본의 최소 필드만 초기 자료로 보존했다. 발표 당일 수집은 정확한 게시 시각을 알 수 없어 사전 기록으로 인정하지 않는다.
- 본문 TOP/BOTTOM 선택 시 `internal_pathways`만 사용한다. `monitor_status`별로 측정·비교·가설을 구분하며 미지지 중고차→수리비 알림은 만들지 않는다. `reference_period`는 **이미 발표한 CPI**의 기준월이다.
- 우측 `mmNewsRail`은 미국 CPI에서만 `briefing.news_ids` 순서로 `external_prices`를 조회한다. 해당 CPI 품목·출처 기준월/관측일·발표예정일을 함께 표시한다. `briefing.target_reference_period`는 **앞으로 발표할 CPI**다. 그 CPI가 게시됐거나 동부 날짜가 `hide_on_or_after_eastern`에 도달하면 숨긴다. 과거 선택월에 최신 뉴스를 붙이지 않는다. 근원 CPI에서는 휘발유·유틸리티 자체 항목을 제외한다. 기존 계란 알림은 별도 계약.
- 외부 급변·지역 요율 시행은 `briefing.alerts`에 따로 표시하며, 기존 카드의 `role_ko`와 `briefing.news_ids` 순서에도 반영하므로 기존 UI에서 같은 카드를 한 번만 렌더링한다. 평소 움직임은 일반 시세로 남긴다. 기존 USDA 계란 알림은 기준과 주기를 변경하지 않는다.
- EIA는 당월과 전월의 같은 월중 주차(1~7일, 8~14일 등) 평균을 비교한다. 전주비는 정확히 7일 전 값이 있을 때만 표시한다. 급변 기준은 동일한 주차 묶음으로 계산한 **직전 36개월 변화율 절댓값의 90백분위수**다. 현재·전월에서 첫 주부터 최소 3주가 연속으로 겹치고 비교 가능한 과거 달이 최소 24개여야 한다. 기준을 엄격히 넘은 상승·하락만 알림으로 올린다. 월말 또는 오늘 기준 10일 넘게 뒤지거나 기준월 이후인 시세는 알림에서 제외한다. 이 평가는 원자료(비계절조정)의 편집 기준이지 CPI 전망이나 통계 검정이 아니다.
- EIA 개별 시계열 실패 시 유효한 다른 시계열은 게시한다. 요청한 시계열이 모두 실패하고 게시 가능한 관측이 없으면 이전 파일을 보존한다. Zillow는 재배포 조건 확인 전 링크만 보관하고 수치 수집을 건너뛴다. 따라서 Zillow 접속 실패는 EIA 갱신을 막지 않는다. Manheim은 링크 전용이다.
- 요율은 전국 자동 수집기가 아니다. `config/cpi_reviewed_rate_orders.json`의 `orders`에 담당자가 검토한 주별 공식 문서만 등록한다. 필드: source_id(해당 *_rate_actions), jurisdiction, provider, applies_to(신규/갱신 또는 가정용 청구대상), approved_on, effective_on, source_url(정부 HTTPS 원문). 적용일이 지난 대상월 건만 지역 사례로 표시한다. 빈 목록은 ‘검토된 사건 없음’이지 ‘전국 요금 동결’이 아니다.

EIA 가정용 난방유(`eia_heating_oil`)와 프로판(`eia_residential_propane`)은 난방철(10~3월)에만
수집한다. 난방유는 `fuel_oil`, 프로판은 `propane_kerosene_firewood`에 연결하며 후자는 전체 바구니가 아닌 일부 품목이다.
단위는 계절조정하지 않은 달러/갤런이다. 전주 값은 정확히 7일
전과, 전월은 겹치는 주차만 비교한다. 10월에는 9월의 월 1회 가격을 사용하지 않는다.
두 가격은 관측 전용으로 급등락 경보나 CPI 전망값을 만들지 않는다. Claude UI 연결:
헤드라인 CPI 화면에서만 `briefing.news_ids`에 `briefing.headline_only_news_ids`를 이어 렌더링한다.
기존 공용 배열에는 두 행을 넣지 않으므로, UI 변경 전에는 근원 CPI에 노출되지 않는다.

### 월간 CPI 감시 바구니 · 식품 / 서비스 / 비식품 상품 / 에너지

기존 `us_public_series_refresh`에서 BLS 이력과 함께
`public/data/us_cpi_internal_watch_v1.json`의 `monthly_focus`를 갱신한다.
새 일정, 신규 API 키, 별도 게시 파일이 필요 없다. 상위·하위 3위와 독립적인 관측 영역이다.

- `groups[]`는 `grocery`, `restaurants`, `services`, `nonfood_goods`, `energy`, `healthcare`. 의료는 원래 서비스와 비식품에 있던 행까지 한 곳에서 볼 수 있도록 통합한다.
  쇠고기·돼지고기·닭고기·계란·치즈의 월간 값은 BLS 소매 지수로, USDA 주간 도매 변동과 별도다.
  `rows[].parent_item_id`는 계층
  표시용이고 일부 하위 항목만 있으므로 합산하지 않는다. `headline_only`는 근원 CPI에서 숨긴다.
- 월간 관측에는 빵·시리얼·생선 및 해산물·우유·커피와 의사 진료·병원 서비스·병원 외래를 포함한다.
  의료 전체 아래 의료 서비스와 의료 상품을 나눈다. 전문 의료, 병원 및 관련 서비스, 건강보험, 의약품·용품을
  구분한다. 입원·외래는 병원 서비스의 하위 항목이다. 어떤 행에 해당 월 값이 없으면 이전 달 값을
  이월하지 않는다. `coverage_optional`인 의료 세부 행은 전체 발표월 계산을 늦추지 않는다.
  의료 상품은 과거 계열을 그대로 보존하되 월간 화면의 전월비는 BLS 발표표처럼 NSA로 표시한다.
- 밀가루·가금류·전지우유·냉동 과일/채소, 가전·신발·생활용품, 보육·보험·요양·대여·동물병원도 모니터링한다.
  선택한 하위 품목은 그 위 분류에 포함된다. 닭고기와 칠면조 포함 기타 생가금류는 가금류 바로 아래에 둔다.
- 학비·보육, 전화 서비스, 대중·여객 교통, 호텔·모텔 등 숙박을 구분한다. 항공료는 대중·여객 교통의
  하위 행이다. 제빵 제품, 가공 과채, 의류 세분류와 자동차 부품도 포함한다. 자동차 부품 월간 표시에는
  발표표와 같이 NSA를 쓰되 기존 계절조정 연구 계열은 보존한다.
- 월간 `energy` 그룹은 헤드라인 CPI에만 표시한다. 휘발유·전기·도시가스·난방유 등의 행은 BLS 소매
  물가지수로, 발표 전 EIA 시세와 별개다. 건강보험 CPI도 개인 보험료 변동률과 동일하지 않다.
- 전월비는 BLS 공식 발표표처럼 계절조정(SA)을 기본으로 한다.
  외식·빵·쌀·가구 및 침구·처방약 등 비계절조정(NSA) 행의 `positive_sa_spike`는 항상 null이다.
  전년비는 별도의 정확히 일치하는 NSA BLS 계열에서 계산한다. 비교월이 미공표면 null이다.
- Claude UI 연결: CPI 카드의 기준월이 `monthly_focus.reference_period`와 같은 경우만
  표시한다. 행별 `mom_adjustment`가 NSA이면 배지를 붙이고, 가중치·기여도는 기존 분해 데이터와 분리한다.
  이 바구니는 예측·인과·기여도 데이터가 아니다.

#### CPI 항목에서 조사한 외부 자료 열기

선택한 항목의 `item_id` 또는 공식 `bls_item_code`로 월간 행을 찾아
`monthly_focus.groups[].rows[].external_links[]`를 소비한다. 각 링크의 `feed`로
`monthly_focus.source_feeds`를 찾아 `/public/data/` 아래 `file`을 읽고, `rows_path`를 따라
배열을 연 뒤 `row_id`와 정확히 같은 `id`를 찾는다. 새 수집 및 별도 배포 파일은 필요 없다.
UI에서 BLS 기준월과 외부 관측일·단위·소스 링크를 별도로 보여준다. 월간 파일은 외부 값을 복제하지
않으므로 USDA·EIA의 독립적인 갱신을 유지한다. 원본 관측 없음·만료·공시 조건은 기존 식품/브리핑에
정의된 규칙을 적용한다. `source_link_only`는 숫자 없이 링크만 표시한다.

- 사과·바나나·상추 등은 BLS 해당 행으로 바로 연결한다. 한 규격의 광고 특가나 벌크 도매는
  전체 소매 CPI와 동일 가격이 아니다. 예: 촉발 신호 없이 버터 → 버터·마가린, 적포도 → 기타 신선 과일.
- 제트유 → 항공료는 원가 자료이며, 프로판 → 프로판·등유·장작은 바스켓의 일부다.
- 밀가루, 전지우유, 냉동 과일·채소, 자동차·트럭 대여, 병원, 건강보험에는 BLS PPI 비교값을 기존 브리핑 갱신에서
  FRED 공개 CSV 한 번으로 읽는다. 실제 PPI 기준월과 비계절조정 표기를 유지한다. CPI 대상월보다 한 달
  넘게 오래된 값은 숨기고, 원문 장애 시 PPI 자료만 미수집으로 표시한다. 공용 뉴스나 경보에는 추가하지 않는다.
  건강보험 CPI는 보험사 유보수익을 간접 반영하고, PPI의 보험료 지표와 기준이 다르다.
- 제빵 제품·호텔/모텔·자동차 부품 역시 동일한 주간 수집 경로에서 업종 PPI를 비교한다. 판매·결제 범위가
  CPI와 달라 업종 이름과 함께 표시하고 자동 경보에는 사용하지 않는다.
- `reference_only`는 `source_url`과 `note_ko`만 표시한다. 신차 KBB와 병원 외래 CMS는 자동
  수집값이나 경보가 아니다. 어떤 외부 링크도 인과 또는 다음 달 예측을 의미하지 않는다.

### 2단계 · CPI 발표 후 외부 근거 대조

`python3 -B build_us_cpi_release_evidence.py --out ../../public/data/us_cpi_release_evidence_v1.json`
을 **BLS 이력 갱신 성공 직후** 미국 내부 감시 명령과 같은 위치에서 실행한다. 별도 키나 Python 패키지 설치는 없다.
기존 workflow의 조건부 stage에 이 출력 파일 하나를 추가한다. 이 PR에서 운영 workflow와 UI는 변경하지 않는다.
현재 외부 감시 파일의 `pre_release_archive`에서 기준월·소스별 첫 알림을 먼저 사용한다(#1171).
아카이브가 없으면 같은 기준월의 현재 브리핑 또는 `--watch`로 지정한 보관 파일을 검증한다.
같은 발표월 출력에 저장된 사전 자료는 이후 외부 감시가 다음 달로 넘어가도 보존된다.
CPI가 급변 기준을 넘지 않으면 대조 행은 만들지 않되, 원래 사전 경보의 아카이브는 그대로 남긴다.

- 순위 없이 BLS 계절조정 지수의 연속월 MoM을 계산해, 품목 자체 직전 36개월(최소 유효 24개월) 양·음방향 P90/P10을
  넘은 품목만 대상으로 한다. 자동차 연료/대중교통 등 집계품목을 휘발유/항공료로 대체하지 않는다.
- `rows[].external_evidence`: 같은 기준월, 같은 BLS 발표 정보, 발표일 **이전** 수집이 확인된 EIA 스냅샷은
  `captured_before_release`. 원래 1단계 경보가 있었다면 `pre_release_alert_id`를 보존해 같은 뉴스처럼 중복 노출하지 않는다.
  발표 전에 저장한 자료가 없으면 같은 관측월의 EIA 개정 이력은 `retrospective_latest_vintage`(발표 후 대조)로만 표시한다.
  방향 일치·불일치는 비계절조정 외부 가격과 계절조정 CPI 사이의 방향 대조이지 설명력·인과·전망이 아니다.
- USDA는 같은 달의 도매가 한 건(월간 소매 방향 대조는 하지 않음), 요율은 그 달에 시행된 공식 지역 명령만 표시한다.
  Manheim은 링크 전용, Zillow는 수치 공개 보류, 검증된 자료가 없으면 `no_verified_external_evidence` 또는
  `source_unavailable`. 연결 소스 없는 CPI 품목은 `unmapped_spike_ids`로 보존한다.
- Claude UI 연결: 미국 CPI 우측의 기존 발표 전 카드와 별도 **이번 CPI 움직임과 대조** 섹션으로 렌더링한다.
  선택 CPI 기준월과 이 파일의 `reference_period`가 동일해야 하며, 근원 카드에서는 `headline_only` 행을 제외한다.
  기존 발표 전 카드는 공개 CPI 기준월이 올라오면 그대로 만료된다.

### USDA 계란 도매가 감시 자동화 인수

`build_us_cpi_food_watch.py`는 USDA AMS 2843 공개 최신 PDF에서 전국 FOB 흰색 대란(일반 사육·등급 규격·5일 가중평균)의
같은 행만 읽는다. API 키는 사용하지 않는다. 직전 보고와 비교해 **3% 이상이면서 다스당 3센트 이상 상승**했을 때만
우측 뉴스 상단에 놓을 `alerts[]`을 낸다. 3%/3센트는 편집 기준이며 전이율이나 통계 모델은 아니다.
대상은 가정식 전체가 아니라 **BLS 세부 품목 계란(SEFH)**만이다. 이전 CPI의 전월비·가중치는 기존 기여도 파일에서 읽는다.

같은 명령과 게시 파일에 `weekly_food_watch.rows`를 추가했다. 전국 종합 박스 쇠고기(LSWWCBS/LM_XB463 → SEFC),
종합 돼지고기 지육 환산가(2680 → SEFD), 신선 통닭 전국 도매 평균(3646 → SEFF01), 40lb 블록 체더(2993 → SEFJ02)만 읽는다.
출처별 보고 주와 규격·단위가 맞는 직전 보고값을 비교하며, 키·원본 저장·별도 예약은 필요 없다.
새 주간 경보의 ±2%는 편집 기준이고, 기준월이 이미 CPI에 게시됐거나 보고가 10일 넘게 오래되면 경보를 만들지 않는다.
직전 CPI의 추정 기여도 절댓값, 추정 상대 가중치 순으로 정렬한다. 이 값은 화면용 자체 계산이며 공식 Table 6과 구분한다.
개별 공급원 실패는 다른 품목 게시를 막지 않는다. 계란 실패 시 마지막 계란 관측은 참고용으로 남기되 경보를 제거하며,
주간 유효 관측도 없으면 이전 산출물을 유지한다.

Claude UI 인수: 계란 전용 `alerts`에는 합치지 않는다(현재 렌더러는 단위를 센트/다스로 고정한다).
미국 **헤드라인 CPI** 우측에서 `weekly_food_watch.rows` 중 상태·만료·기준월이 맞는 관측과 경보를 표시한다.
`label_ko`, 원 단위, 관측주·발표일, `target`의 직전 CPI 기준월을 따로 쓴다.
체더는 치즈의 일부, 통닭은 닭고기 바스켓의 일부다. 출처 움직임을 가정식 전체나 다음 CPI 전망으로 확대하지 않는다.

같은 수집기는 USDA AMS 3324의 미국 본토 광고 특가를
`weekly_food_watch.retail_produce.rows`에 별도로 기록한다. 그래니 스미스 사과·바나나·적포도·러셋 감자·황색
양파 외에 네이블 오렌지(4lb), 그레이프 토마토(10oz), 로메인 하트(3개입), 베이비 당근(1lb)도
같은 품종·포장 단위로 주간 비교한다. 하스 아보카도는 크기 표시 없는 개당 광고만, 브로콜리는
크라운 컷 파운드당 광고만 사용한다. 각각 기타 신선 과일·채소의 일부다. 버터는 체더와 동일한 AMS 2993 보고서에서 별도 표로 읽어
도매 품목으로 분류한다. 소매 광고 가격은 실제 결제가·도매가와 구분한다. 양쪽 값이 있는 행만 변화율을
기록하며 양주 광고가 각 3,000건 이상이고 변화폭이 10% 이상일 때만 편집 기준에 따른 관찰 카드를 만든다.
CPI 공시 기준월로 `alert.target_reference_period`를 검사하고 만료일도 확인한다. 포도는 기타 신선 과일,
양파는 기타 신선 채소의 부분 사례다. 별도 키·스케줄·산출물 없이 기존 식품 수집기로 갱신한다.

```bash
# New for anti/scripts/macro_monitor 에서, pypdf 6.14.2를 사용
python -B -m unittest discover -s tests -p 'test_cpi_food_watch.py'
python build_us_cpi_food_watch.py --out ../../public/data/us_cpi_food_watch_v1.json
```

Claude 연결 사항:

1. 영업일 오후 USDA 발행 이후 GitHub Actions에서 하루 한 번 실행. 평일 예시 `15 19 * * 1-5`(UTC). 수동 실행도 열어둔다.
   기존 CPI 월간 갱신과 별도이며 `us_cpi_food_watch_v1.json` 한 파일만 게시한다. 보고서가 같으면 결과 파일도 바뀌지 않는다.
2. 실행 실패 시 기존 결과를 게시 파일에 덮어쓰지 않는다. 경보는 `expires_on_us_eastern`이 지났거나 대상월 BLS CPI가 이미
   게시됐다면 렌더링하지 않는다. 배포 재실행으로 새 뉴스가 중복되지 않도록 `observation_id`로 구분하되 슬롯 `id`는 고정이다.
3. `mmNewsRail` 앞 미국 헤드라인 CPI 전용 슬롯에서 `alerts[]`을 먼저 그린다. NaN`다음 발표에서 볼 CPI` 계란 → 직전 CPI 수치 → USDA 원문 순으로 표시한다. 근원 CPI 우측에는 띄우지 않는다.
   계란이 탑·바텀 순위에 없더라도 이 슬롯은 독립적으로 표시한다. 텍스트는 시장 관찰로 표시하고 CPI 전망값은 만들지 않는다.

## 프로토타입 UI (기존 app.js 미수정)

```bash
cd "New for anti"
python3 -m http.server 8765
# open http://localhost:8765/macro_monitor.html
```

파일: `macro_monitor.html` · `macro_monitor.css` · `macro_monitor.js`

## 소유

엔진·스냅샷 = Cursor. 메인 대시보드(`app.js` 등) 연결 = Claude 별도.
