# 한국 LNG·연료탄 기상 수요 전망

LNG와 석탄 탭에서 같은 렌더러와 전망 파일을 사용한다. 한전 및 자회사의 발전용 LNG·유연탄 월별 소비량과 한국가스공사 9개 지역본부의 도시가스용 공급량을 비교할 수 있다. 각 시계열은 원래 집계 범위로 표시한다.

## 데이터 갱신

Python 3.11 및 무료·키 없는 공개 자료를 사용한다. 파일과 함께 예보 발행일, 관측월, 추정 방식 및 모델 검증 결과를 게시한다.

```sh
python3 -m pip install -r 'New for anti/scripts/energy_demand/requirements.txt'
python3 'New for anti/scripts/energy_demand/build.py' --cache /tmp/gtd-nmme-monthly
python3 'New for anti/scripts/energy_demand/weekly.py'
python3 'New for anti/scripts/energy_demand/global_outlook.py' --cache /tmp/gtd-energy-global
python3 'New for anti/scripts/energy_demand/heat_outlook.py' --cache /tmp/gtd-nmme-monthly
python3 -B -m unittest discover -s 'New for anti/scripts/energy_demand'
```

월별 명령은 KEEI 월보와 가스공사 CSV에서 실적을 수집하고 NOAA NMME 계절예보로 1~3개월 전망을 계산한다. 수집기의 NOAA 캐시는 격자 원본 대신 지역별 요약만 보관한다. 월별 자료는 예보 발행 및 실적 개정에 맞춰 다시 빌드한다. 단기 명령은 NOAA GEFS 00 UTC 앙상블 평균에서 향후 14일의 09·21시 KST 기온을 샘플링한다. 5개 도시의 단순 평균으로 주간 난방도일(18°C)·냉방도일(24°C)을 제공한다. 단기 톤 단위 추정은 해당 주기의 소비 실적을 확보하고 검증할 때 추가한다. 월별 파일은 발행 후 35일, 단기 파일은 실행에 사용한 NOAA 발행일로부터 한국 날짜 기준 2일까지 표시한다.

활성 워크플로는 저장소의 운영 담당이 연결한다. 권장 주기는 월별 전망 및 실적 주 1회, 단기 신호 매일 00 UTC 예보가 완성된 뒤다. 두 명령은 원자적으로 각자의 파일을 교체한다. 외부 자료 수집에 실패하면 기존 스냅샷과 실제 발행일을 보존한다.

## 수요 계산과 해석

- 동일 월 전년치와 최근 3년 동월 평균을 기준으로 비교한다. 월별 기상 모델은 5개 도시의 기온 편차에 대한 계절별 민감도를 추정한다. 해수면온도를 추가한 후보는 Niño 3.4 및 한반도 남동 해역 편차를 사용한다.
- 과거 NOAA 발행분을 예측기간별로 순서대로 재실행한다. 한전 실적은 대상월 3개월 뒤, 가스공사는 해당 분기 다음다음 달부터 역사적 모형에 입력하는 보수적 가정을 쓴다. 최신 구간의 실제 발행일과 각 시점의 미개정 실적 전체가 확보될 때까지 결과는 개정치 기반 재현 검증으로 해석한다.
- 같은 검증 월에서 이른 구간과 늦은 구간 모두 평균절대오차가 5% 이상 개선될 때 기상 후보를 채택한다. 해수면온도 효과는 선택된 기존 모형 대비 같은 기준으로 평가한다. NOAA 입력이 없거나 검증에서 개선되지 않으면 계절 기준 전망을 표시한다.
- 예측구간에 같은 예측기간의 재현 오차 분포를 반영한다. 기상 전망에는 NOAA 앙상블 평균을 사용하므로 이 구간은 개별 기상 구성원의 직접적인 시나리오 확률과 정의가 다르다. 평년 날씨 대비 증감은 채택된 모형에서 예보 편차를 0으로 두고 다른 값을 유지해 구한다.
- 현재 발전 수요는 공개 실적을 대상으로 한 통계 모델이다. 발전소별 정비·가용량, 연료 가격, 재생발전, 전국 합산 범위, 수입량 변환 및 해외 시장은 별도의 실제 입력과 검증이 필요하다.

[에너지통계월보](https://kesis.keei.re.kr/board.es?bid=0013&mid=a10301010000) · [한국가스공사 공급량](https://www.data.go.kr/data/15049902/fileData.do) · [NOAA NMME](https://ftp.cpc.ncep.noaa.gov/NMME/archive/) · [NOAA GEFS](https://registry.opendata.aws/noaa-gefs/)

NMME, Kirtman et al. (2014). NOAA, NSF, NASA 및 DOE가 NMME를 지원하며 NCEP, IRI 및 NCAR의 자료 제공에 기반한다. [데이터 이용 안내](https://ftp.cpc.ncep.noaa.gov/NMME/archive/2026110800/data.html)

## 주요국 합계

국가 비교에는 Ember의 석탄·가스 발전량(TWh)과 JODI의 LNG 수입 및 발전·열생산용 천연가스 투입량(PJ)을 사용한다. JODI의 TJ 보고값을 1,000으로 나누어 PJ로 표기한다. 가스 투입에는 배관가스도 포함될 수 있다. JODI 비교성 미평가 보고값도 포함하며, 지표별 최신 월이 기준월보다 4개월 넘게 오래됐거나 월별 이력이 부족한 시장을 목록에 표시한다. Ember 영국 발전량 범위는 그레이트브리튼이다.

각 시장은 대표 도시 기상예보와 Niño 3.4 수온을 같은 기간의 계절 기준모형과 비교한다. 검증을 통과한 기상 보정분만 표시한다. 발전량 세계 비중은 Ember 세계 실적을 분모로 쓰고, 같은 시장이 모두 보고한 최근 공통 12개월로 계산한다. 합계 예측구간은 국가별 예측 오차가 겹치는 월의 합산 오차로 추정한다. 합계에 사용할 공통 과거 오차가 부족한 경우 중앙값만 표기한다. 한국의 별도 탭에는 한전 및 가스공사의 기존 톤 단위 시계열이 연결된다.

[Ember 월별 전력 통계 및 CC BY 4.0](https://ember-energy.org/data/monthly-electricity-data/) · [JODI 가스 세계 데이터베이스](https://www.jodidata.org/gas/database/data-downloads.aspx) · [JODI 지표 정의](https://www.jodidata.org/gas/support/user-guide/data-available-in-the-jodi-gas-world-database.aspx)

## 한국 겨울 난방·공정열 시나리오

12~2월을 한 겨울로 묶는다. 연료탄은 에너지통계월보 3.5의 비금속광물 업종 유연탄 소비(아역청탄 포함)를 사용한다. 이 범위에 시멘트 등 공정열 수요가 들어간다. 가정 난방용 도시가스는 월보 4.4의 가정용 도시가스에서 취사분을 차감한 PJ 추정치다. 산업부 연간 취사용 통계의 과거 3개년 평균 일일 소비를 공시된 총발열량 42.7 MJ/Nm³로 환산하고 월 달력 일수에 따라 차감한다.

NASA POWER 5개 지점의 월평균 기온과 NOAA 관측 Niño 3.4 수온, 과거 같은 용도의 월별 소비를 결합한다. 겨울 월별 실측 기온 및 당시 11월 NOAA 계절예보를 각각 입력해 순차 재현 오차를 확인한다. 기상 후보는 관측 기온을 적용했을 때 계절 기준보다 오차가 5% 넘게 줄고 검증 월이 8개월 이상일 때 사용한다. 당시 계절예보를 사용한 오차도 화면에 함께 표시한다. 검증은 잠정치·개정치로 수행하며 실적 공개 지연 3개월을 가정한다.

평년·한랭·온난은 각각 월평균 기온 편차 0°C, −2°C, +2°C와 중립 Niño 3.4를 가정한다. 현재 계절예보 조건은 발행일을 표시하며, 월평균 기온으로 난방 부하를 근사한다. 공정열 카드의 조업량 시나리오는 단위 생산당 투입량을 고정한 민감도 계산이다.

선형 추세 시나리오는 같은 훈련 자료에 연도 변수를 추가한다. 난방용은 선택된 기상 조건도 같이 적용한다. 기본 추정과 추세 추정은 과거 발행 예보에서 같은 검증 월을 비교한다. 전체와 앞·뒤 구간의 오차를 표시하며, 사용량 추세 시나리오의 수치는 기본 전망과 별도로 확인할 수 있다. 가스 난방 가구 수, 건물 효율 및 공정별 생산량·연료 전환은 현재 투입 데이터 범위에 포함되지 않는다.

[KESIS 에너지통계월보](https://kesis.keei.re.kr/board.es?bid=0013&mid=a10301010000) · [산업부 취사·난방 도시가스](https://www.data.go.kr/data/3053099/fileData.do) · [NASA 월별 기온](https://power.larc.nasa.gov/docs/services/api/temporal/monthly/) · [NOAA Niño 지수](https://www.cpc.ncep.noaa.gov/data/indices/sstoi.indices)

## 한국·일본·중국·미국·EU 27개국 겨울 수급

```sh
python3 'New for anti/scripts/energy_demand/balance_outlook.py' \
  --as-of 2026-12-05 --cache /tmp/gtd-balance-20261205 \
  --weather-cache /tmp/gtd-energy-global/markets
```

세계 전망 빌드의 `markets` 캐시에는 NOAA 월별 발행분이 들어간다. 수급 모델은 11월 자료로 12~2월을 예측하며, 자료를 개정·갱신할 때는 새 `--cache` 디렉터리를 쓴다. 스냅샷의 상대 경로는 `public/data/energy_balance_outlook_v1.json`이다.

- 연간 수요는 1990년 이후 EIA 국제 연간 소비와 Eurostat EU 27개국 총내수를 사용한다. 석탄은 EIA 석탄 및 Eurostat 고체 화석연료 집계다. Eurostat 전환 투입, 최종 소비, 생산과 무역은 각각의 밸런스 항목으로 공개한다. 관측 범위를 유지하고 단계가 다른 값을 합산하지 않는다. 연간 전망은 최근값, 3년 평균, 5년 선형 추세를 같은 예측기간으로 순차 재현해 선택한다.
- 월간 가스는 JODI와 Eurostat를 사용한다. 중국은 공급에서 계산한 내수, 나머지는 공시된 관측 내수다. EU LNG 실적은 월별 총수입에서 EU 회원국으로 보고된 원산지의 수입을 차감한 값이며 일부 원산지는 미지정이다. LNG 수입·수출의 전망 기준은 최근 3개 동월이다. 결측은 0으로 보간하지 않는다. 가스 총발열량의 90%, EIA 석탄 총발열량의 95%를 저위발열량 환산 근사치로 적용한다. 실제 조달 사양의 발열량은 별도로 확인한다.
- 시장별 5곳에서 NASA POWER 일별 온도에 18°C 기준을 적용해 난방도일을 계산한다. 한 시장 안에서는 지점을 동일 가중한다. NOAA 11월 예보를 당시 시점에서 3개월 공시 지연을 두고 재현한다. 5개 겨울 이상 공통 표본에서 겨울 합계 MAE가 5% 이상 개선될 때 HDD를 적용하고, Niño 3.4는 채택된 HDD 대비 같은 기준으로 검증한다. 재현 오류는 최신 개정자료를 사용한 추정치다. 평년은 1991~2020년이며 초기 재현에서는 당시까지 집계된 기간만 사용한다. 한랭·온난은 평년 대비 ±2°C의 민감도이며 계절 확률을 부여하지 않는다.
- 석탄 발전은 Ember 전체 발전량과 석탄 발전 비중을 추정해 전력 산출량을 구하고 효율 기본값 36%로 나눠 투입 PJ를 계산한다. 이 추정의 범위는 발전이다. 가정 난방 계산은 유효열 × 공급 비중 ÷ 효율, 시멘트 계산은 클링커 생산량 × 소성로 열 원단위 × 석탄 열량 비중 ÷ 석탄 저위발열량을 적용한다. 한국의 가정 난방·비금속광물 별도 추정과 EU의 연간 가정 난방 최종 열량 실적이 참조값으로 표시된다. 다른 시장은 동일 정의의 최종용도 실적이 입력되기 전까지 사용자 입력 시나리오로 제공한다.
- 추가 LNG는 월별 가스 수요, 기초·목표 기말재고, 생산, 배관·기타 순유입, LNG 수출 등 별도 유출, 확정 도착량을 모두 받은 뒤 계산한다. JODI 월말 재고는 해석 날짜를 붙이며 기존 재고 데이터의 EIA·GIE 작업재고는 참고로 표기한다. 확정 도착량과 재고 목표에 기본값을 부여하지 않는다. 톤 표기는 49.2 GJ/톤의 참고 환산값이다.

## 주요 발전 시장의 석탄·가스 투입 전망

```sh
python3 'New for anti/scripts/energy_demand/thermal_power.py' \
  --as-of 2026-12-06 --cache /tmp/gtd-thermal-power-20261206
```

한국을 기본 시장으로 열고, 월별 합계에는 EU 27개국과 EU 회원국 개별 자료를 중복 집계하지 않는다. Ember 무료 CSV에서 총발전·석탄·가스가 모두 보고된 기간을 사용한다. 자료를 갱신할 때는 새 캐시 디렉터리를 사용한다.

총발전량에 석탄·가스 발전 비중을 곱해 월별 발전량을 산출한다. 전년 동월, 최근 동월 평균, 최근 12개월 발전량·연료 비중 변화 후보를 각 예측기간별로 순차 평가한다. 2개월 공시 지연을 가정하며 최소 18개 공통 검증 월에서 두 연료의 평균 WAPE가 5% 이상 줄면 기준 모형을 교체한다. 10~90분위 과거 오차를 연료별 발전량 범위로 표시한다. 재현 평가는 최신 개정 계열을 사용한다. 기상, 연료 가격, 설비 정비·급전 일정은 모형 입력에 포함하지 않았다.

월별 실적이 없거나 마지막 공통 실적이 전망월보다 5개월을 넘겨 오래된 시장은 Ember 연간 자료를 사용한다. 최근 실적 유지와 최근 3년 평균을 같은 예측기간으로 순차 평가한다. 연간 전망은 월별 합계와 별도로 표시한다.

연료 투입은 `발전량(TWh) × 3.6 ÷ 효율`을 저위발열량 PJ로 제공한다. 기본 효율은 석탄 36%, 가스 50%다. 전환 계산에서 두 연료의 합계 발전량을 유지하고 효율을 변경할 수 있다. LNG 환산에는 사용자가 입력하는 LNG 공급 비중과 저위발열량을 적용한다. 환산량을 LNG 수입·추가 조달 실적으로 집계하지 않는다.

[Ember 월간](https://ember-energy.org/data/monthly-electricity-data/) · [Ember 연간](https://ember-energy.org/data/yearly-electricity-data/)

### 한국·일본·미국 발전연료 실측 모형

```sh
python3 -m pip install 'duckdb>=1.5.2,<2'  # 일본 자료의 새 캐시를 생성할 때 사용
python3 'New for anti/scripts/energy_demand/fuel_burn.py' \
  --as-of 2026-12-06 --cache /tmp/gtd-power-fuel-20261206
```

원천 파일과 NOAA 수치 요약은 캐시에 둔다. 한국은 에너지통계월보에 실린 한전·발전자회사의 유연탄과 LNG 소비 중량을 사용한다. 일본은 자원에너지청 전력조사 표 4의 전기사업자 화력발전소 소비 중량을 Queria 공개 정리본에서 읽는다. 석탄은 수분 포함 중량, LNG는 톤 값이다. 미국은 EIA 월간 에너지 리뷰 2.6의 전력 부문 소비를 사용하고 총발열량을 저위발열량 PJ로 환산한다. 세 시장 모두 동일한 집계 범위를 가진 원천 실적과 전망을 비교하며, Ember 전국 발전량 기반 PJ와 합산하지 않는다.

전년 동월, 최근 3년 동월 평균과 최근 12개월 소비 변화 후보를 공시 지연 3개월을 둔 순차 재현으로 평가한다. 최근 36개월 중 공통 표본 18개월 이상, MAE 5% 이상 개선 시 기준을 교체한다. 한국의 기온 후보는 실제 발행되었던 NOAA NMME 예보를 사용하며 재현 표본의 앞·뒤 구간에서 모두 5% 이상 개선될 때만 선택한다. 기온 후보에 붙은 MAE는 두 모형의 공통 표본을 사용한다. 일본과 미국은 소비 실적 기반 후보만 평가한다. 가격·발전소 일정은 입력에 포함하지 않았다. 전망 범위는 과거 오차의 10~90분위이며 최신 개정 실적으로 검증한다.

[한국 에너지통계월보](https://kesis.keei.re.kr/board.es?bid=0013&mid=a10301010000) · [일본 자원에너지청](https://www.enecho.meti.go.jp/statistics/electric_power/ep002/results.html) · [METI 공개 정리본](https://queria.io/datasets/queria/enecho) · [미국 EIA](https://www.eia.gov/totalenergy/data/browser/index.php?tbl=T02.06) · [NOAA NMME](https://ftp.cpc.ncep.noaa.gov/NMME/archive/)

대만은 경제부 에너지서 월보 3-05의 대만전력·민간 발전소 실적을 사용한다. 석탄은 중량, 수입 LNG 사용량은 기체 부피로 표시한다. 공개 월별 이력이 42개월보다 짧을 때는 전년 동월(일수 보정)을 참고 전망으로 제시한다. 연간 및 누계 행을 제외하고 검증 오차와 범위는 표시하지 않는다. [대만 경제부 에너지서 월보](https://ea01.moeaea.gov.tw/a0303/02/newest/monthly/?tab=%E9%9B%BB%E5%8A%9B)

### 태국 발전용 연료 및 LNG 수입

태국은 EPPO 표 5.4-1의 태국 전력공사(EGAT) 발전소 갈탄·천연가스 소비를 사용하며 민간 발전소를 이 집계에 합치지 않는다. 공식 `.xls` 수집에는 `xlrd>=2.0.2,<3`이 필요하다. 2025년까지의 과거 가스 월별 값은 연간 열과 대조해 월 총량과 일평균의 구간을 식별한다. 월간 현황의 일평균은 해당 달의 일수로 곱한 뒤 모두 백만 m³로 환산한다. 갈탄은 EGAT가 공개한 매모 발전설비 전환을 반영해 2026년 1월 이후 일평균으로 전망한다. 전환 이후 재현 표본은 별도로 제공하고 검증 구간은 충분히 쌓인 뒤 산출한다. 전국 LNG 수입은 JODI의 모든 용도 공급 지표이며 EGAT 천연가스에 배분하지 않는다. [EPPO 전력통계](https://www.eppo.go.th/energy-statistics/electricity-statistic/) · [EGAT 설비 변경](https://www.egat.co.th/sustainability/en/environment/climate/) · [JODI](https://www.jodidata.org/gas/database/data-downloads.aspx)

EU 27개국은 Eurostat의 같은 업종 코드 `TI_EHG_MAP`를 사용한다. 경탄과 갈탄은 두 품목이 모두 보고된 달의 주사업 전력·열 생산자 인도량(톤)을 합한다. 가스는 같은 생산자 범위의 전환 투입량을 저위발열량 PJ로 환산한다. 석탄 인도와 가스 투입은 개별 시계열로 표시하며 석탄 재고 변화나 자가발전 소비로 해석하지 않는다. [Eurostat 월별 고체연료](https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_sffm/default/table?lang=en) · [Eurostat 월별 가스](https://ec.europa.eu/eurostat/databrowser/view/nrg_cb_gasm/default/table?lang=en)

발전 전망에서 EU 전체와 독일·폴란드의 국가별 화면을 전환할 수 있다. 회원국의 석탄·가스는 EU와 같은 Eurostat 업종 정의를 쓰며 전년 동기 연료 실적과 Ember 발전량을 각각 비교한다. 12월 발행분은 최근 7개 겨울 중 실적이 완전한 기간만 사용해 겨울 합계와 1월의 WAPE를 각각 비교한다. 공시 지연은 3개월로 가정하며 최신 개정 실적을 사용한다. 5개 겨울 이상에서 전년 동월이 두 기간 모두 더 잘 맞으면 해당 회원국 연료의 12월 발행 전망에 전년 동월 기준을 적용한다.

중국의 발전소 1차 석탄·이탄과 천연가스 전환 투입은 UN 에너지밸런스의 2022·2023년 수치를 연간 실적으로 제공한다. 월별로 배분하거나 동일 표의 열전용 생산과 합치지 않는다. 중국의 월 전망은 기존 Ember 발전량과 효율 환산을 사용한다. [UN 에너지밸런스 중국 원표](https://unstats.un.org/unsd/energystats/pubs/balance/2023/bcf.pdf#page=12)
