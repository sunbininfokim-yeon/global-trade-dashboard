# 2026-12-30 노르웨이 유·가스전, 해양청(Sodir) 원본 대조

브랜치 `claude/norway-fields-sodir`. `claude/ccus-ep-review`(#1630) 위에 쌓았다. #1630을 먼저 병합한다.

## 한 일

- `scripts/resource_monitor/norway_sodir.py`: FactPages 표 9개를 받아 `public/data/norway_fields_sodir.json`과 대조표 `review/norway_sodir_diff.md`를 만든다. 원본 CSV는 커밋하지 않는다.
- 139곳 중 138곳 연결(유·가스전 106, 발견 32). 거리로는 연결하지 않았다. Countach는 등록부에 S2와 S3로 나뉘어 있어 남겼다.
- 화면: 해양청 단계와 개발 승인일, 연도별·월별 생산량, 최고 연도, 최근 12개월 비교, 매장량, 자원 등급, 출처 간 차이.
- 시추공 32건(탐사 26, CO₂ 저장 6)은 상태, 날짜, 내용물, 좌표가 원본과 모두 같다. 좌표 차이는 0.1 m 미만이다. `ccus_ep.json`은 고치지 않았다.

## 알아둘 것

- 25/9-5 S: 등록부는 아직 시추 중(12-17 수정)이고 내용물이 비어 있다. 건공은 해양청 RSS 발표(12-23) 근거다. 등록부가 바뀌면 다시 확인한다.
- 25/7-13: 등록부와 RSS 모두 가스·콘덴세이트 발견(Linga)이다.
- Global Energy Monitor의 35/10-10 S (Carmen) 위치는 이름만 같은 6507/8-9 (Carmen) 자리다. 이 화면만 시추공 위치로 바꿨고 `countries/NOR.json`을 쓰는 다른 지도에는 옛 위치가 남아 있다. Othello도 84 km 떨어져 있다.
- 해양청에만 있는 유·가스전 36곳은 이름만 적고 지도에는 넣지 않았다.
- `areas.py`는 pyproj 3.8에서 ED50 변환을 찾지 못한다(변환 설명 형식이 바뀜). `norway_sodir.py`는 두 형식을 모두 읽는다. `ccus_ep`를 다시 만들 때 고쳐야 한다.

## 확인하지 못한 것

| 대상 | 이유 |
|---|---|
| www.sodir.no 기사 본문 | 호스트는 열리지만 사이트가 자동 접속을 막는다. RSS의 제목과 요약만 확인했다. 25/9-5 S의 ‘저류층에 물이 차 있었다’는 설명은 확인하지 못했다 |
| 값 15개가 다른 이유 | 해양청이 나중에 고쳤는지, Global Energy Monitor가 다른 자료를 썼는지 알 수 없다 |
| ccus_ep/check_panel.py | 이 환경에 파이썬용 Playwright가 없다 |

## 남은 것

- 자동 갱신은 예약하지 않았다. 월별 자료가 나오면 스크립트를 손으로 실행한다.
