# 2027-01-01 Claude — 호주 가스관 일간 물동량

- `gas_storage_daily.yml`의 물동량 단계가 AEMO 가스 게시판에서 호주 가스관 흐름을 읽는다(`scripts/pipelines/aemo_flows.py`).
- 실제 파일을 열 수 없는 환경에서 AEMO 문서만 보고 만들었다. **첫 실행 뒤 `flows_v1.json`의 `aemo_review.held`를 보고 `NAMES`를 채울 것.** 맞지 않는 값은 싣지 않게 되어 있다.
- 서호주(댐피어–번버리 등)는 별도 게시판이라 빠져 있다.
