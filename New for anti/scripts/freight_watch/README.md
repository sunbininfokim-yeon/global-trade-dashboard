# Freight watch — 운송비 기사와 시세기관 인용 기사

해상운임, 항만·하역, 철도·화차, 바지선 비용 기사와 Argus·McCloskey·Platts를 인용한 현지 기사를 품목·국가별로 정리한다.

```
commodity_reports (수집, board: "freight" 소스 9개)
  → freight.py   제목 규칙으로 종류·방향·인용 기관 분류
  → rights.py    저작권 규칙 검사 (어기면 빌드 실패)
  → public/data/freight_watch_v1.json → freight-watch.js 카드
```

```bash
python3 -m unittest discover -s tests
python3 freight.py explain "Tarif tongkang batubara naik"
python3 freight.py build            # --no-fetch: 공공 통계를 새로 받지 않음
```

## 저작권 규칙 (`rights.json`, 2026-12-30 공개 약관 기준, 법률 자문 아님)

1. 기사는 **제목·링크·매체·날짜**만 저장한다. 요약, 본문, 사진은 저장하지 않는다. 기사 페이지도 열지 않는다.
2. **기사에 인용된 시세를 숫자로 뽑지 않는다.** 신문이 옮긴 Argus 가격도 Argus의 가격이다. 제목에 적힌 숫자는 제목의 일부로만 남는다.
3. Argus, S&P(Platts), OPIS·McCloskey, Baltic Exchange 사이트의 글은 쓰지 않는다. 앞의 둘은 약관이 자동 수집을 막고, 나머지는 약관을 확인하지 못해 같은 기준을 적용했다.
4. 남의 기사를 통째로 옮겨 싣는 매체는 쓰지 않는다.
5. 숫자는 `open_data`에 적힌 공공 자료만 쓴다. 미국 농무부 운송보고서의 **해상운임은 민간업체(O'Neil) 자료라 제외**했다.
6. 14일이 지나면 지운다.

삭제 요청이 오면 `reposters`에 도메인을 넣는다. 다음 빌드부터 빠진다.

## 읽는 법과 한계

- `cites`는 제목에 기관 이름이 있는 경우, `cites_by_search`는 검색어에만 있던 경우다. 뒤쪽은 기사에서 확인한 것이 아니다.
- `wide`는 품목을 밝히지 않은 벌크선·화차 기사다. 그 배와 화차가 주로 싣는 품목에 "이 품목 특정 아님"으로 붙인다.
- 방향은 제목 단어로만 정한다. 새 제목에 대한 정확도는 아직 재지 않았다.
- 구글 뉴스 RSS는 과거 약관에서 비상업적 이용만 허용했다. 현행 조건은 확인하지 못했다. 이 서비스는 무료로 운영한다(2026-12-30 사용자 확인). 유료화나 광고를 붙이게 되면 먼저 확인하거나 매체 RSS로 옮긴다. 이 폴더만이 아니라 `gn_` 소스 전체에 해당한다.
