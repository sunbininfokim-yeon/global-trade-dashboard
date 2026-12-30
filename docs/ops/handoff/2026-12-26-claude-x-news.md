# 2026-12-26 Claude · 트위터(X) 글을 다룬 보도

- 새 엔진 `New for anti/scripts/us_executive/x_news.py` + `us_exec/x_news.py`, 워크플로 `us_executive_x_news_refresh.yml`(하루 4회). 비용 드는 X·Grok API를 쓰지 않는다.
- 화면: 정책 › 미국 › 행정부 첫 화면과 각 부처의 "트위터(X) 보도" 탭, 정치 › 미국 › 뉴스·정책 브리핑의 "트위터(X) 보도" 분류.
- 중복 규칙과 기준값은 `scripts/us_executive/README.md` 마지막 절.
- `voices.py`와 따로 도는 이유: Google 뉴스가 한 실행에 25회쯤에서 막는다. 명단은 `state/voices.json`에서 읽으므로 그 파일을 지우면 멈춘다.
