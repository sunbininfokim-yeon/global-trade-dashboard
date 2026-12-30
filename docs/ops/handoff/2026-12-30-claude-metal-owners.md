# 금속광산 소유주·매장량 채우기

브랜치 `claude/metal-owners-reserves`. 금속광산 2,453곳 중 소유주 675 → 838곳, 매장량 215 → 235곳.

- 이미 열어 본 회사 보고서(`updates/`)로 소유주를 적음: `scripts/facility_owners/owners.json`의 `report`.
- 검색으로 찾은 값과 주소를 `scripts/mine_facts/seeds.json`에 적고, GitHub에서 원문을 열어 대조함. 소유주도 대조한다(회사 이름, 지분율).
- 금속광산은 원자료(ICMM)에 가동 상태가 없어 매일 찾는 순서에서 빠져 있었다. 신뢰도 High인 곳을 넣어 1,157곳이 대기한다.
- 같은 문서는 한 번만 받는다. PDF 한 쪽이 깨져도 나머지는 읽는다.

## 한계

- 신뢰도 High인 1,335곳 중 647곳은 소유주가 아직 없다. 나머지 1,118곳은 옛 광산이 많아 뒤로 미뤘다.
- Geoscience Australia의 가동 광산 지도에는 소유주 항목이 없다. 서호주 MINEDEX는 비상업 조건이라 쓰지 않았다.
- 지분율은 원문에 적힌 것만 넣었다. 회사 이름만 확인한 곳은 비고에 적었다.
- 병합 뒤 `Resource sanctions daily`가 돌면 Bissa Bouly(Nordgold)에 제재 표시가 붙는다.
