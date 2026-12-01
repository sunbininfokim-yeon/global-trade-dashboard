# 미국 예산 수집

`refresh_budget.py`는 Treasury MTS 표 1·3·6과 OMB 공식 링크의 엑셀 6종을 읽어
연간·월별 실적·정부안·검토된 법률/CBO 근거를 하나의 JSON으로 생성한다. API 키·Supabase·AI 호출은 없다.

저장소 루트에서:

```sh
python3 -m pip install -r 'New for anti/scripts/us_budget/requirements.txt'
python3 'New for anti/scripts/us_budget/refresh_budget.py' --output-dir /tmp/us-budget-staged
US_BUDGET_STAGED_DIR=/tmp/us-budget-staged node --test 'New for anti/scripts/us_budget/budget_live.test.mjs'
```

위 명령은 임시 폴더만 쓴다. 로컬 공개 JSON에 반영하려면 검증 후 실행한다.

```sh
python3 'New for anti/scripts/us_budget/publish_budget.py' --staged-dir /tmp/us-budget-staged --outcome success
```

기존 `refresh_mts.py --dry-run`은 같은 수집·검증을 임시 폴더에서 실행한다.
`--verify-snapshot`은 기존 검토본의 MTS 월별 값을 읽기 전용으로 재확인한다.

## 출력과 실패 처리

- `budget_live_v1.json`: 새 연간 표·부처/국/계정·최근 36개월·최신 FY 누계·출처·최근 수정 이력·법률/CBO 연결.
- `collection_status_v1.json`: 마지막 시도·마지막 성공·성공 데이터 ID·성공/실패 상태.
- 기존 `annual_v1.json`, `mts_live_v1.json`, `sources.json`은 변경하지 않고 대체 자료로 보존한다.

모든 수집·기간·금액 검증이 끝나야 새 금액 묶음을 atomic replace한다. 실패하면 오류 기록만 생성하고
기존 금액 파일은 보존한다. 게시 단계는 데이터 ID/해시와 발표본의 역행 여부를 다시 검사한다.
워크플로의 실패 실행도 실패 기록만 main에 반영할 수 있으므로 화면에서 실패를 숨기지 않는다.
검증 단계에서 실패한 금액 파일은 게시하지 않는다.

확인 지연 96시간·MTS 기준일 경과 65일은 화면의 점검 기준이며 공식 발행 기한 판정이 아니다.
MTS `record_date`는 회계 자료 기준일이다. 보고서를 실제로 공개한 날짜로 표시하지 않는다.

## 연간 자료 계약

OMB의 공식 Historical Tables/Supplemental Materials 페이지에서 가장 최근 FY의 링크를 찾는다.
URL의 업로드 월을 추측하지 않으며, 같은 발표본의 1.1·2.1·8.1·8.5·8.7·PBD outlays가 모두 필요하다.
새 FY의 일부 파일만 공개되었거나 표 구조·단위가 달라지면 이전 정상 자료를 유지하며 실패를 표시한다.

- 최근 5개 **완료** 회계연도를 표시한다. 진행 중 FY 누계는 연간 결산으로 승격하지 않는다.
- OMB의 실적/estimate 표기를 구분한다. 최신 완료 연도가 아직 OMB 추정치이면 해당 연도의 9월 MTS 실적을 쓴다.
- FY2027 정부안 비교는 같은 2026/04 발표본의 FY2026 정부 추정이다. 뒤의 MTS 실적과 섞지 않는다.
- 표 8.1의 십억 달러·일반 Historical Tables의 백만 달러·PBD의 천 달러를 각각 USD로 변환한다.
- 국방은 재량 051/053/054만 포함한다. 계정의 분할 행은 합치고 상위·하위 합계를 중복 합산하지 않는다.
- 정부안의 음수 Allowances와 순액을 보존한다. 미확인 금액·점선 표기를 0으로 바꾸지 않는다.
- 같은 MTS 기준일의 수정도 재검증하며, 관측 월별 금액 수정은 최근 100회 이력에 남긴다.
- 원본 XLSX/API 캐시를 커밋하지 않는다. 공개 URL·응답 해시·단위·발표본을 JSON에 함께 기록한다.

## 예산의 상태와 금액

`proposal.year.status = proposal_estimate`는 정부안의 **지출 추정(outlays)**이다.
`enacted_budget`의 확정 예산권한은 별도 근거가 아직 수집되지 않아 `status: not_collected`, `amount: null`이다.
정부안 지출 추정으로 확정 예산권한을 채우지 않는다. 집행 실적은 Treasury의 현금 수지다.
세 개의 금액은 서로 다른 개념이므로 집행률을 임의로 계산하지 않는다.

## 자동 실행과 검증

기존 `Refresh US budget monthly actuals` 예약(UTC 월~금 21:23)을 그대로 사용한다.
한국시간은 화~토 오전 06:23이며 GitHub 예약은 지연될 수 있다. 별도 예약을 추가하지 않는다.
수집 job은 contents 읽기 권한만 가지며, main 전용 게시 job만 쓰기 권한을 가진다.
PR·작업 브랜치·dry_run·verify_snapshot 실행은 main의 금액/상태를 게시하지 않는다.
동시 실행은 직렬화하며, main 충돌 시 JSON을 텍스트 병합하지 않고 검증 파일을 재적용한다.
기존 deploy.yml의 같은 workflow 이름 연결을 유지한다. 실제 병합·배포 성공은 별도로 확인해야 한다.

```sh
python3 -m unittest discover -v -s 'New for anti/scripts/us_budget' -p 'test_*.py'
node --test 'New for anti/scripts/us_budget/us_budget_data.test.mjs' 'New for anti/scripts/us_budget/budget_live.test.mjs'
```

## 부처·산하기관·계정

`annual.agency_details[FY]`는 의무/재량/순이자별 기관→국→계정의 outlays 트리다.
분야별 지출과 같은 금액의 다른 분류이므로 두 보기를 더하지 않는다. 기관 식별에는 이름 대신 OMB 기관/국 코드를,
계정에는 OMB 계정·Treasury 기관·CGAC 기관 코드를 함께 쓴다. 음수·이전 연도만 금액이 있는 계정도 보존한다.
실적은 OMB가 실제로 실적으로 제공한 연도만 쓴다. 현재 FY2026 실제 계정 자료는 미확인이다.

## 세출법·임시예산·CBO 검토 프로필

`funding_review.json`은 사람이 원문을 검토한 범위다. 새 자료를 발견했다고 금액이나 법적 효력을 자동 확정하지 않는다.
현재 CR P.L.119-103의 일반 기한/예외와 기존 세출법 12개 분야 참조를 보관한다. 전체 확정 예산권한은 미집계다.
`funding.py`는 법률/의회/법안번호·제정일·기한·참조를 확인하고 해시 변경을 재검토로 남긴다.
NARA 법률 목록은 세출 관련 제목을 검토 후보로만 찾는다. 실패 시 이전 후보를 보존하고 후보 수를 미확인으로 표시한다.
후속 법률의 효과와 각 사업 예외를 검토하기 전에는 모든 사업이 해당 기한까지 유효하다고 확정하지 않는다.

CBO 초안은 원래 버전·기준선·기간·연간 환산 여부를 유지한다. BA와 outlays, 별도 의무지출/세입 영향은 서로 다른 표다.
원문 검토 후 프로필을 추가/변경하고 연도별·누계 항등식을 검사한다. 직접 PDF 다운로드 실패와 검토 날짜를 표시한다.
재시도는 프로필의 `retry_not_before` 및 직전 시도 후 7일 중 늦은 시각부터다. 새 PDF도 수치 재검토 전 자동 반영하지 않는다.
다른 종류의 법률은 해당 조항/근거를 검증하는 어댑터와 회귀검사를 추가해야 하며 현재 CR 검증기를 그대로 적용하지 않는다.
법안 연결은 Congress/type/number 전체 ID가 일치해야 한다. 제목 유사도로 재정효과를 배정하지 않는다.

새 API 키·유료 AI 호출은 없다. 전체 비압축 묶음은 현재 약 5 MB이며 법안 페이지에서는 버튼 클릭 시만 읽는다.

## 현재 임시예산·협상 해설

`funding_context_review.json`은 법률 사실과 날짜가 있는 협상 입장/보도/분석을 사람이 검토한 입력이다.
금액 수집 시각과 해설 검토 시각을 섞지 않도록 별도 공개 파일을 만든다.

```sh
python3 'New for anti/scripts/us_budget/build_funding_context.py'
python3 'New for anti/scripts/us_budget/build_funding_context.py' --check
```

`--law-file /path/to/law.htm`을 추가하면 검토된 GovInfo 원문 해시·법안·기한을 대조한다.
현재 프로필은 2026-12-02 검토(법률 원문 해시 재확인), 의회 진행 집계는 11-03 CRFB 기준이며 11-26·12-02 Congress.gov 재확인에서 변동이 없었다.
Congress.gov는 화면 출처 허용 호스트에 없어 링크로 넣지 않고 집계 메모에만 기록했다. 쟁점별 근거는 각 표시 날짜 기준이다.
CR에서 이미 조치한 사안은 미해결 협상 쟁점과 별도 상태다. 정파별 책임 주장은 당사자 입장이다.
검토 유효일(현재 12-09) 또는 일반 CR 기한을 넘으면 재확인 필요로 표시한다. 자동 날짜 연장은 없다.
새 합의·후속 법률을 확인하면 출처/상태를 함께 재검토한 후 다시 생성한다. 새 AI/API 키는 필요 없다.

화면은 최신 완료 FY 실적을 기본 선택한다. FY2027 outlays는 OMB 계정표 합계, receipts는 세입표,
deficit은 차이로 계산한 연간 추정이며 CR 기간의 금액이 아니다.
FY2026 총액과 Treasury 표 6의 부처·조정항목 실적은 표시하지만 미확인 BEA/계정 분류는 채우지 않는다.
완료 FY의 `budget.agency_actuals`를 연간 묶음에 보관해 live FYTD가 다음 FY로 넘어가도 상세가 사라지지 않는다.
