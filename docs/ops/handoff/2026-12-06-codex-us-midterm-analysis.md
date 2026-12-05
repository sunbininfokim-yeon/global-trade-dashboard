# 2026년 미국 중간선거 주별 사후 분석

미국 정치에서 **선거 결과**를 열고 주를 선택합니다. 전국 표에서 주 이름을 누르면 같은 선택기로 이동합니다. 상원, 하원, 주지사 행을 펼치면 득표, 조사 격차, 후보 캠프 총수입 및 외부지출과 원문이 나옵니다.

## 기준과 출처

- 하원 435석, 상원 35석, 주지사 36곳의 결과 범위는 기존 승자 및 결선 명부와 일치합니다. 득표 자료는 일치하는 주 선거당국 기록을 우선하고, 그 외에는 [NPR의 AP 개표 결과](https://apps.npr.org/2026-election-results/)를 연결합니다. 기사 승자 발표, 개표, 주정부 인증은 기존 화면에서 구분합니다.
- 하원 직전 의석은 [하원 사무처 명부](https://clerk.house.gov/xml/lists/MemberData.xml)를 기준으로 합니다. 공석은 마지막 재임 정당으로 계산합니다. [재획정 9개 주](https://ballotpedia.org/Election_results,_2026:_U.S._House)는 주 전체 의석 수만 전후로 비교합니다.
- 계파는 119대 현직 의원과 화면에 연결된 코커스 명단, 참가자 명단, 투표 성향 분석을 사용합니다. 중복 가입은 그룹마다 집계합니다. 같은 주의 해당 원 본선에서 이름으로 확인한 후보만 당선·낙선으로 분류합니다. 은퇴, 경선 탈락, 다른 직위 출마 등은 별도 증거가 필요하므로 본선 결과 미대조로 표시될 수 있습니다.
- 조사 격차와 실제 격차는 각각 당선자 수치에서 상대 후보 수치를 뺀 값입니다. 같은 후보의 검토된 마지막 선거 전 본선 조사 한 건을 표시합니다. 등록·투표 가능 유권자 조사를 구분하고, 경선이나 강제 양자 및 순위선택투표의 단계가 다른 문항은 격차 비교에서 제외합니다. 캘리포니아 1·6·22·48구에는 [USC 원발표](https://dornsife.usc.edu/news/stories/usc-dornsife-poll-finds-democrats-leading-in-four-california-congressional-races-redrawn-under-prop-50/)에서 확인한 미결정자 재질문 전 수치를 보완했습니다.
- 캠프 총수입은 FEC 요약의 신고 기간과 링크를 표시합니다. 슈퍼팩, 하이브리드 PAC, 단일후보 독립지출, 기타 연방 외부지출과 주 공시 독립지출은 별도 항목입니다. 동일한 후보와 선거 단계를 확인할 수 있는 공시에 한해 금액을 표시합니다. 공급원에 연결되지 않은 공시나 미확인 금액은 빈 값으로 보존합니다. 주지사 캠프 모금의 주별 공시 연결이 남아 있습니다.
- 플로리다 10구는 [주정부 공시상 무투표 당선](https://dos.elections.myflorida.com/candidates/CanList.asp?elecid=20261103-GEN&status=All)이므로 득표율이 비어 있습니다. 미네소타 1구는 [주정부 재검표](https://electionresults.sos.mn.gov/Results/Recount/Index?ersElectionId=201&recountId=63&scenario=RecountStatewide)의 317표 차를 적용합니다. 루이지애나 5·6구는 결선 대기입니다.

## 재생성

```sh
cd 'New for anti'
python3 scripts/election_watch/build_us_midterm_analysis.py --as-of 2026-12-06
node --test js/elections/tests/*.test.mjs
```

수집한 NPR 원문으로 다시 검증할 때는 `--npr-dir <디렉터리>`에 주 코드별 JSON 50개를 둡니다. 별도 `--output`으로 기존 파일을 덮지 않고 검증할 수 있습니다. 이 사후 분석은 독립 스냅샷입니다. 결선 발표로 기존 결과 명부가 갱신되면 해당 경주의 이전 비교가 가려지고, 다음 재생성에서 해당 선거 결과를 반영합니다.
