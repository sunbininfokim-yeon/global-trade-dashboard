# 2027-01-01 Claude — 파이프라인 실제 물동량

- 자원 모니터 › 파이프라인에 용량과 별도로 '실제 물동량'을 넣었다. 데이터는 `public/data/pipelines/flows_v1.json`, 방법은 `scripts/pipelines/README.md`.
- 공개 실적은 `scripts/pipelines/flows_src.py`에서 고친다. **검색 발췌로만 확인했다.** 원문을 열 수 있는 환경에서 대조할 것.
- 일간 4곳(메드가스·트랜스메드·프란파이프·발틱파이프)은 `gas_storage_daily.yml`이 하루씩 쌓는다. `europe_observations.py`의 지점 이름이 바뀌면 `DAILY`도 고쳐야 한다.
- 남은 일: ENTSOG 지점 추가(튀르크스트림 스트란자, TAP, 그린스트림 등), 캐나다 CER과 미국 EIA의 월별 자료. 지점 키와 파일 형식을 확인할 네트워크가 필요하다.
