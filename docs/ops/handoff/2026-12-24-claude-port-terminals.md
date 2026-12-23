# 항만 석탄·LNG 터미널 연결 · 2026-12-24 · Claude

- 석탄 터미널 272곳을 항만 216곳에, LNG 터미널 352곳을 항만 279곳에 연결했다. 위치 근사는 석탄 7곳, LNG 89곳이고 화면에 "위치 근사"로 표시한다.
- 10km 안에 항만이 없는 석탄 122곳, LNG 146곳은 연결하지 않았다(`unlinked`). Cameron, Corpus Christi처럼 큰 터미널도 포함된다. 거리 기준을 넓히면 다른 항만에 잘못 붙을 수 있어 그대로 두었다.
- 규칙과 갱신 방법은 `scripts/resource_monitor/README.md`. 주간 항만 갱신으로 항만이 바뀌면 `port_terminals.py --write`를 다시 돌린다(원본 통합문서 필요).
- 병합과 배포는 사용자 확인 뒤에 한다. index.html 캐시 번호가 GEM 상세 PR과 겹치면 큰 쪽 +1로 맞춘다.
