# 미국 멕시코만 유·가스전 (2026-12-31)

브랜치 `claude/usa-gulf-fields`. #1653(브라질) 다음에 병합한다.

- 대조 결과는 `scripts/resource_monitor/review/us_bsee_diff.md`, 자료는 `public/data/us_gulf_fields_bsee.json`, 생성 코드는 `us_bsee.py`.
- 위치 5곳(Dover, Whale, Leon, Tiberius, Shenandoah)을 실제 시추공 위치로 옮겼다. 상세 값은 `facility_details/USA`에 있다.
- 한 유전에 자산이 여럿이면 유전 줄을 따로 두고 순위에는 유전만 넣는다.
- 캐나다와 미국 육상에 필요한 자료 목록은 `scripts/resource_monitor/review/onshore_sources.md`.

## 확인하지 못한 것

- 20곳은 BSEE 유전 번호와 연결하지 못했다. 대부분 아직 유전 번호가 없는 발견지다(Kaskida, Tiber, Sparta 등).
- 연간 생산량 22개가 다르다. 신고가 나중에 고쳐졌는지, 자산 범위가 다른지는 원본만으로 알 수 없다.
- BOEM 사이트(`www.boem.gov`, `www.data.boem.gov`)는 네트워크 설정에 없어 접속하지 않았다. 같은 매장량 파일을 BSEE 사이트에서 받았다.
