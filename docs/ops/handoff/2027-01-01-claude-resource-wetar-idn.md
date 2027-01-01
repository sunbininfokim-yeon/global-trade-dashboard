# 웨타르 광산을 인도네시아로 바로잡음 (2027-01-01, Claude)

브랜치 `claude/resource-wetar-idn`. 초안 PR 까지.

## 무엇이 틀렸나

ICMM 원본이 `ICMM08937 Wetar` 의 나라를 Timor-Leste 로 적었다. 웨타르는 인도네시아 말루쿠의 섬이고,
ICMM 이 준 좌표도 인도네시아 땅이다. USGS 도 말루쿠 광산으로 적는다(`IDN0050`, `IDN0055`).
지금까지는 나라와 좌표가 어긋나 "위치 검토" 로 남았고 세계 지도에도 나오지 않았다.

## 바꾼 것

- `site_fixes.py` 에 나라 수정 표 `COUNTRY` 를 추가했다. ICMM 이 이 행을 고치면 생성이 멈춰 알 수 있다.
- 원본의 나라는 `detail.country_raw` 에 남긴다. 좌표는 바꾸지 않았다.
- USGS 의 광산과 제련 설비를 연결해 운영사 PT Batutua Tembaga Raya 가 나온다.
- `updates/southeast_asia.json`: 가동(2025-12), 회수 구리 2024년 13,902톤·2025년 10,454톤, 매장량·자원량.
  노천 매장량은 소진됐고 남은 매장량은 비축광이다.
- 동티모르의 금속은 "원본에 없음" 에서 "미수록" 으로 바뀐다. ICMM 의 동티모르 행이 이것뿐이었다.

## 생성 방법

전체 `build.py` 는 일부 원본이 없어 돌지 않는다. `cis_draft.py --add southeast_asia` 를 썼고,
없는 정유소 원본은 게시본으로 대신했다. 수정 전 코드로는 차이가 0 이었고, 수정 후에는 웨타르 관련 값만 바뀌었다.

## 검증

Python 테스트 526개(`python -m unittest discover -s tests`), `validate.py --draft` 통과. 전체 개수를 고정한 검사 6곳은 웨타르 이동분만큼 1씩 고쳤다. 파일을 하나씩 직접 실행하면 `unittest.main()` 이 없는 파일은 아무것도 검사하지 않고 통과로 보이니 discover 로 돌릴 것. 브라우저 테스트 3개는 이 환경에서 CDN 이 막혀 GitHub 에서 확인한다.
