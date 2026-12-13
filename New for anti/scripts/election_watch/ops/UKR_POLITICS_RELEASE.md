# 우크라이나 정치 브리핑 배포

공식 발표, 주요 보고서, 언론 기사, 공식 X 계정을 정치 대시보드의 우크라이나 화면에서 확인한다. 공개 범위는 국방·정보기관, 의회 국방 감독과 주요 야당 지도부, 가상 대선 여론조사 상위 인물이다. 여론조사 기준과 날짜는 `config/ukr_politics_sources.json`에서 관리한다.

수집기는 대통령령, 국방부 임명 발표, 대통령령 번호를 명시한 ArmyInform 보도와 기관 공식 명부를 확인한다. 총사령관·총참모장·육군 사령관·국방장관·국방정보국장·보안국장의 공식 교체를 직책별로 반영한다. 효력일에 재임을 종료하고 직무대행과 후임 발표 대기를 표시한다. 조회가 막히면 마지막 근거와 날짜를 보존한다. 공식 X 버튼은 출처로 직접 연결한다.

## 배포 담당자

1. 같은 폴더의 `ukr_politics_news_refresh.yml`을 `.github/workflows/`에 설치한다. 매 2시간에 한 번 돌며 수동 실행도 지원한다.
2. `.github/workflows/deploy.yml`의 `workflow_run.workflows`에 `Refresh Ukraine politics news`를 추가한다.
3. `New for anti/index.html`의 `js/elections/index.js` 버전을 해당 시점의 다음 값으로 올린다.
4. `python3 -B tools/ops/check_deploy_chain.py`를 실행하고 배포한다.
5. 우크라이나 수집을 수동 실행해 발행 시각이 갱신되었는지 확인한다. 운영 경로 `/politics/UKR/politics_news`를 열어 4개 탭, 국방부 기사 이동, 우크라이나 독립 보도와 주요 보고서의 링크를 확인한다.
