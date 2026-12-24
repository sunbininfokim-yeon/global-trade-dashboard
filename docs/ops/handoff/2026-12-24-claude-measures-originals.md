# 생산 조절 조치 원문 확인 (2026-12-24, Claude)

- 상태: 원문은 아직 한 건도 읽지 못했다. Default 환경에서 정부 사이트가 모두 막혔고 이 세션은 환경을 옮길 수 없다.
- 전체 59건 중 정부 원문 주소를 찾은 것 29건. 나머지는 보도만 있다.
- 이라크 밀: 2026/27년 면적 확대 보도를 반영해 공급 방향을 감소에서 양방향으로 고쳤다.

## `global-trade-dashboard` 환경에 추가할 도메인 (32개)

```
apps.fas.usda.gov
cocobod.gh
epbcpublicportal.environment.gov.au
jdih.esdm.go.id
jdih.kemendag.go.id
kliimaministeerium.ee
peraturan.bpk.go.id
portal.sma.gob.cl
tribunalambiental.cl
www.chibi.gov.cn
www.chinamine-safety.gov.cn
www.cighci.org
www.dcceew.gov.au
www.esdm.go.id
www.fas.usda.gov
www.gov.cn
www.gzwm.gov.cn
www.ipcn.nsw.gov.au
www.kejaksaan.go.id
www.kemendag.go.id
www.legislation.qld.gov.au
www.legisweb.com.br
www.miit.gov.cn
www.mincom.gov.gh
www.ndrc.gov.cn
www.nea.gov.cn
www.pib.gov.in
www.pmo.gov.my
www.revenue.nsw.gov.au
www.rijksoverheid.nl
www.sernageomin.cl
zimlii.org
```

`www.gov.br`는 이미 허용돼 있다.

## 새 세션에서 할 일

1. `catalogue/*.json`의 `official_unread` 링크를 직접 열어 제목, 발행 기관, 날짜, 핵심 수치를 대조한다.
2. 맞으면 해당 출처와 발동 기록을 `official`로 바꾸고 `last_verified`와 `status`를 채운다. 틀리면 내용을 고친다.
3. 열리지 않으면 그대로 두고 사유를 적는다. 검색 요약만 보고 `official`로 올리지 않는다.
4. 수출통제 모니터의 인도네시아 규정 36·37·38/2026 원문도 확인한다 (해당 행 재검토일 2026-12-31).
