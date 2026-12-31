# 호주 유·가스전 (2026-12-31)

브랜치 `claude/aus-fields`. 병합 순서는 #1643 → #1645 → 이 PR.

- 대조 결과는 `scripts/resource_monitor/review/au_fields_diff.md`, 자료는 `public/data/au_fields_official.json`, 생성 코드는 `au_fields.py`.
- 국가와 안 맞는다고 표시됐던 5곳은 오류가 아니었다. `site_fixes.py`의 `COUNTRY_OK`로 정리했고 이제 지도에 나온다.
- Scotia는 67 km 벗어나 있어 시추공 SCOTIA 1 위치로 옮겼다.

## 확인하지 못한 것

- 빅토리아 앞바다, 남호주, 노던준주의 좌표와 생산량. NOPTA 지도 서버는 `www.nopta.gov.au`로 넘긴 뒤 연결을 끊고, `services.ga.gov.au`와 `dme.nt.gov.au`는 자동 접속을 거절(403)했다. 빅토리아 파일은 이메일로 신청해야 받는다.
- 서호주 등록부는 2019년 4월 추출본이다. 새 파일은 `data-downloads.slip.wa.gov.au`에 있으나 로그인이 필요한지 확인하지 않았다.
- Clifford East, Combabula, Ramyard, Reedy Creek은 Global Energy Monitor가 같은 점에 찍었다. Brees, Favre, Brady도 같다. 유전별 공식 위치를 찾지 못해 그대로 두었다.
