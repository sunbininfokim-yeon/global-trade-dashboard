# LDA·FARA 통합 활동 카드와 벡터

목표: "반도체·광물·에너지·데이터센터·자동차·특정 기업(쿠팡 등)에 대해 어느 기업·국가가
어디(의회·부처)에 로비하는가"를 LDA와 FARA를 한 번에 검색한다.

## 역할

| 부분 | 담당 | 위치 |
|---|---|---|
| 카드 변환·임베딩 계산 | Claude | `scripts/lobbying/cards.mjs`, `embed_cards.mjs`, `.github/workflows/lobbying_vectors.yml` |
| Supabase 카드·벡터 테이블·함수 | Claude (2026-12-10 사용자 지시로 적용) | `supabase/migrations/20261210120301_lobbying_activity_cards.sql` |
| 기존 수집 실패(텍스트 대기열·claim)·원문 축소 | **Codex** | 아래 Codex 프롬프트 |
| 검색 API·화면 | Claude | `scripts/lobbying/api.mjs`, `New for anti/policy-lobbying/` |

계산은 GitHub Actions(`AI_STUDIO_API_KEY`)에서 하고, 결과는 Supabase에만 저장한다.
Cloudflare에는 새 저장소(Vectorize·R2)를 쓰지 않는다. 워커는 검색어만 그때그때 768차원으로 임베딩한다.

## 카드 한 장 = LDA 이슈 블록 1개 또는 FARA 활동 1개

| 필드 | LDA | FARA |
|---|---|---|
| `actor_name`, `actor_kind`, `actor_country` | 의뢰인 (`client`) | 외국 의뢰인 (Gemini 추출, 인용문 검증) |
| `foreign_entities`, `countries` | 외국 지분 기업과 국가 (`foreign_entities`) | 의뢰인 국가 |
| `intermediary` | 로비회사 (registrant) | 등록기관 |
| `targets`, `target_branches` | 이슈 블록의 정부기관 (2021-02-14 이전은 비움) | 접촉 대상 |
| `issue_code` | LDA 일반 이슈 코드 | – |
| `abstract` | 설명문 600자 | 쟁점 + 인용문 600자 |
| `summary_ko` | – | 기계 요약 |
| `themes`, `theme_signals` | 키워드·이슈 코드로 붙인 주제와 그 근거 | 키워드 |
| `text_hash` | 임베딩 입력 해시 — 같은 문장은 벡터 1개를 공유 | 〃 |
| `source_url` | lda.gov 원문 | efile.fara.gov PDF |

벡터에는 **무엇을(설명문)**만 넣는다. 누가·어디에는 필터 컬럼이다.
실측(2026-12-10, LDA 40,191블록): 설명문 기준 고유 30,390개, 의뢰인·기관까지 넣으면 39,647개로 거의 안 줄었다.

## 분리 원칙

- 미국 정책 검색(`policy_search_*`, 발의·기존 법안·행정명령·규정)과 인도네시아 테이블과 **섞지 않는다**.
  로비 카드는 `lobby_cards`·`lobby_text_vectors`·`lobby_card_search` 만 쓰고, 다른 테이블에 트리거를 걸지 않는다.
- 법안과의 연결은 지금은 **명시적 ID 링크**(`lobby_policy_links`, confirmed)만: 카드마다 `policy_links` 로 붙고,
  `policy_type`+`policy_id` 필터로 "이 법안을 언급한 로비"를 찾는다.
- 나중의 의미 연결(로비 내용 ↔ 법안 요약)은 같은 모델이므로 가능하다: 법안 1536 벡터의 앞 768을 잘라 정규화하면
  같은 공간이 된다. 그때도 결과는 별도 "후보" 테이블에 두고 확정 링크와 구분한다.

## 실측 결과 (2026-12-10 Actions)

- `measure`: 카드 41,455 (LDA 41,418 · FARA 37), 2026년분 고유 문장 31,433, 768 halfvec 예상 heap 50MB + HNSW 55MB
- `sample` (400문장, 한국어 주제 질의, 3072 대비 상위10 겹침): 1536 0.9–1.0 · **768 0.9–1.0** · 256 0.6–0.9
  → 768 확정. 키워드 주제 일치율 768은 5개 주제 모두 1.0.

## 용량 기준

- 모델 `gemini-embedding-001`, **768차원, halfvec** (벡터당 약 1.5KB; 현 미국 정책은 1536 float32 = 6KB)
- **수집 범위 (2026-12-10 사용자 확정)**: LDA는 신고 연도 2021부터 (이슈별 기관 정보가 2021-02-14부터 있음).
  1999년까지 받으면 원본만 연 0.35GB × 27년이라 받지 않는다. FARA 메타데이터는 전체, PDF 본문은 저장하지 않는다(요약+링크).
- 벡터: **최근 2년 전체 + 그 이전은 주제 라벨 또는 외국(비 US) 연결이 있는 카드만** (`wantsVector`).
  나머지 카드는 주제·국가·기관·이름 필터로 검색된다.
- 실측 단가: 카드 1.7KB/장, 벡터(+HNSW) 4.1KB/개. LDA 1년 ≈ 신고 8.4만 건 → 카드 약 15만 장.

## DB 서버 메모리 (2026-12-10 확인)

- 컴퓨트 Micro: shared_buffers 224MB. 미국 정책 HNSW(684MB)가 캐시를 차지해 로비 의미 검색이
  캐시가 비면 3~4초, 차 있으면 0.1초. 필터 검색은 0.06초.
- 대응: 미국 정책 벡터를 768 halfvec으로 축소 — **완료 (2026-12-11, PR #1361)**: 테이블 878→250MB, 벡터 인덱스 804→183MB.
  9.4만 행 HNSW 하나는 Micro 에서 못 만들어 부분 인덱스 6개 + `policy_search_nearest()`. 콜드 2~6s, 웜 0.06~0.3s.
- 참고: 대시보드의 "Storage Size 18GB/100GB"는 Postgres가 아니라 Storage 버킷이고 대부분 `idn-collector-state`(22GB, 1,486개).
- `sample` 모드가 같은 표본을 3072/1536/768/256으로 잘라 상위 10개 겹침을 보고한다. 768 품질은 이 결과로 확정한다.

## Supabase 계약 (적용됨: 20261210120301)

`embed_cards.mjs --mode write` 가 부르는 함수. 모두 service_role 전용, 8초 statement timeout 안에서 끝나야 한다.

```sql
-- 카드: card_id 기준 upsert. 행 = cards.mjs 출력에서 embed_text 를 뺀 JSON.
create table public.lobby_cards (
  card_id text primary key,
  version text not null,
  source text not null check (source in ('lda','fara')),
  record_id text not null references public.lobby_records(record_id) on delete cascade,
  source_url text not null,
  occurred_on date,
  filing_year int,
  actor_name text, actor_kind text, actor_country text,
  foreign_entities jsonb not null default '[]',
  countries text[] not null default '{}',
  intermediary text,
  targets text[] not null default '{}',
  target_branches text[] not null default '{}',
  issue_code text,
  abstract text not null default '',
  summary_ko text,
  review_status text not null,
  themes text[] not null default '{}',
  theme_signals jsonb not null default '{}',
  text_hash text,
  updated_at timestamptz not null default now()
);
-- 필요한 인덱스(예시): themes·countries GIN, (source, occurred_on desc), text_hash,
-- actor_name/intermediary 이름 검색(trgm 또는 tsvector), targets GIN.

-- 벡터: 문장 해시당 1개.
create table public.lobby_text_vectors (
  text_hash text not null,
  model text not null,
  dims int not null check (dims = 768),
  embedding extensions.halfvec(768) not null,
  created_at timestamptz not null default now(),
  primary key (text_hash, model, dims)
);
-- HNSW: using hnsw (embedding extensions.halfvec_cosine_ops)

lobby_upsert_cards(p_rows jsonb) returns integer                  -- 최대 500행
lobby_card_vectors_missing(p_hashes text[], p_model text, p_dims int) returns text[]
lobby_upsert_card_vectors(p_rows jsonb) returns integer           -- [{text_hash, model, dims, embedding: number[768]}]
```

검색 함수(이후 API에서 사용): 필터(주제·국가·이름·기관·연도·출처) + 선택적 쿼리 벡터 →
카드 목록(유사도순 또는 날짜순). 벡터가 없는 오래된 카드는 필터·키워드로만 걸린다.

같은 차원 기준을 미국 정책(`policy_search_passages`, 현재 1536 float32 · 1.68GB)에 적용하는 것도 권한다:
저장된 벡터 앞 768개를 잘라 정규화해 halfvec 으로 바꾸면 재계산이 필요 없다(MRL). 전환 전 상위 10개 겹침을 비교할 것.

## 실행 순서

1. 이 PR 병합 → Actions › *Lobbying activity cards and vectors* › `measure` (Gemini·쓰기 없음)
2. `sample` 로 768 품질 확인
3. Codex 마이그레이션 적용 → `write`
4. 매일 18:47 UTC 정기 `write` (증분, 2026-12-12~): 저장된 진행 지점(`lobby_card_cursor`)에서 6시간을
   뺀 시각 이후 바뀐 `lobby_records` 만 `(updated_at, record_id)` 인덱스 순서로 읽고 그 활동만 카드로
   만든다. 카드 500장 배치마다 진행 지점을 그 배치 마지막 레코드의 `updated_at` 으로 옮기고, 실행이
   20분(`--budget-minutes`)을 넘으면 배치 사이에서 멈춘다 — 다음 실행이 그 자리부터 잇는다. 배치 사이 3초 쉼
   (`--pause-seconds`). 2026-12-24 Supabase Disk IO 예산 경고 후 50분·무휴식에서 줄였다 (Micro 는 IO 버스트 예산이 작다).
   (2026-12-19~23: record_id 순 페이지가 PK 를 훑어 42초 → 매일 HTTP 500. #1473 에서 인덱스 순으로,
   진행 지점 테이블은 `20261223230000_lobbying_card_cursor.sql`, 적용 완료.) FARA 는 수십 건이라 매번 전체.
   수동 실행 `changed=full` 이면 전체 재작성, ISO 시각을 넣으면 그 시각부터.
   인덱스: `lobby_records(source, updated_at, record_id)`, `lobby_cards(source, updated_at desc)`
   (`20261212010000_lobbying_cards_incremental.sql`, 적용 완료).
   한계: 수정 신고에서 사라진 활동의 옛 카드는 지우지 않는다 (카드 id = 활동 id).

## Codex 시작 프롬프트 (사용자가 Codex에 붙여 넣기, 2026-12-12 갱신)

```
LOBBYING DB 정리를 맡아 줘. 먼저 docs/ops/lobbying-vectors.md, docs/ops/TASKS.md 의 LOBBYING-VECTORS-20261210 행, docs/ops/handoff/2026-12-11-claude.md 를 읽어.

현재 상태 (Claude 완료, 건드리지 말 것):
- 활동 카드·벡터: lobby_cards 51,504장, lobby_text_vectors 38,866개 (768 halfvec). 매일 18:47 UTC 증분 write (#1363).
- 모회사 국가 매핑 카드 v2 (#1367), 검색 화면·API /api/us/lobbying/cards (#1368).
- 미국 정책 policy_search_passages 768 halfvec + 부분 HNSW 6개 + policy_search_nearest() (#1361).
- Claude 담당 파일: scripts/lobbying/{cards,embed_cards,parents,api}.mjs, .github/workflows/**, _worker.js, New for anti/**, lobby_cards·lobby_text_vectors·policy_search_* 함수.

할 일:
1. 최신 main 에서 codex/lobbying-db-cleanup-<날짜> 브랜치. 모든 RPC는 authenticator statement_timeout 8초 안 — 고친 뒤 EXPLAIN (ANALYZE, BUFFERS) 를 PR 에 붙일 것.
2. 매 실행 실패 중인 두 잡 (lobbying_policy_refresh.yml, 2026-12-08~12 스케줄 6회 연속 실패, 둘 다 "Database HTTP 500" = 8초 타임아웃):
   - collect (text): fara:text 스트림의 본문 대기열 조회(scripts/lobbying/sync.py, lobby_records?…order=last_text_attempt…). 정렬(last_text_attempt asc nulls first, source_date desc nulls last)과 같은 순서의 부분 인덱스, 또는 대기열 RPC.
   - structure (fara): lobby_claim_structure 가 lobby_records 를 순차 스캔. 재개 작업 먼저 → 새 문서는 부분 인덱스로 고르는 두 단계로. (structure (lda) 는 현재 성공 — 같은 함수면 깨지지 않게.)
   - 고친 뒤 Actions 에서 두 잡을 workflow_dispatch 로 한 번씩 돌려 성공 확인.
3. 원문 대신 요약+링크 원칙: lobby_records.raw_payload·pages·body_text, lobby_record_versions 전체 사본을 줄이는 계획을 숫자(테이블별 용량, 지우면 줄어드는 양, 영향받는 함수·화면)와 함께 제안만. 삭제·컬럼 제거는 사용자 확인 후.
   주의: embed_cards.mjs 가 raw_payload->>filing_year, raw_payload->foreign_entities 를 읽는다. 지우려면 먼저 별도 컬럼으로 옮기는 안을 내고 Claude 몫 코드 변경 목록을 적어 줘.
4. Micro compute 라 DB 메모리(shared_buffers 224MB)가 빠듯하다. 새 인덱스는 필요한 것만, 크기를 PR 에 적을 것.
5. 운영 DB 적용·PR 병합은 사용자 확인 후. 끝나면 ./tools/ops/handoff.sh codex "요약과 남은 TODO".
```

## Supabase 컴퓨트 등급 결정 (2026-12-30, 사용자)

- **현재: 1안 — Micro 유지 + 디스크 IO 최적화.** 적용 내역: #1494, #1625.
- **2안: Small 로 올리기** (2026-12-24 공식 문서 기준 약 +$5/월). 사용자가 "2안으로 바꾸자"고 하면 이 항목을 뜻한다.
- **결제가 걸린 변경은 반드시 사용자에게 먼저 묻는다.** 그 시점의 가격을 다시 확인해 금액과
  재시작(잠깐 중단)을 알리고, 명시적으로 승인받은 뒤에만 진행한다.
- 2안을 권할 조건: 1안이 모두 적용되고 일주일 뒤에도 (a) Disk IO 경고 메일이 다시 오거나,
  (b) 정기 작업이 DB 시간 초과(HTTP 500)로 계속 실패하거나, (c) 검색 첫 조회가 자주 8초를 넘길 때.
  Gemini `HTTP 402`(선불 크레딧 소진)는 DB 등급과 무관하다.

## 수집 먼저, 분류·벡터는 나중 (2026-12-30, 사용자)

- **수집** (`lobbying_policy_refresh.yml`): 출처를 하나씩 순서대로(`max-parallel: 1`), 요청 간 4.5초(분당 약 13회,
  LDA 익명 한도 15회 이내), 저장마다 2초 쉼(`LOBBYING_COMMIT_PAUSE`), DB 5xx 는 5·10·20초 뒤 재시도.
- **구조화(Gemini)** 는 정기 실행에서 뺐다. 크레딧 충전 뒤 `structure` 의 `if` 에 schedule 조건을 되돌린다.
- **카드와 벡터는 따로 간다**: 카드(주제·국가·기관은 규칙)는 Gemini 없이 저장하고, 벡터는 별도 진행 지점
  `lobby_card_cursor.source = 'lda-vectors'` 를 쓴다. `HTTP 402` 면 벡터만 기다리고 실행에는 경고가 남는다.
  한 번에 LDA 카드 3만 장까지 읽는다.
- **저장 한도**: 수집기는 DB 6GB 에서 스스로 멈춘다 (2026-12-30 현재 5.2GB, 2025년 신고 백필 중).

## 법안 ↔ 로비 기업·금액 (2026-12-31, 사용자)

- **범위:** LDA 는 2025년 신고분부터(우리 법안 DB 와 같은 119대). 과거분을 다 받으면 30일 쉬고, 최신 신고는 매번 받는다.
- **연결 방법:** 신고서는 보통 법안 번호만 적고 의회 회기를 안 적는다. 번호 옆에 그 법안의 **제목 단어**가 있으면
  `verified`, 번호만 같으면 `number`(화면에서 빼고 건수만 표시), 옛 회기 표시가 있고 제목이 다르면 버린다.
  `lobby_refresh_bill_filings` 가 카드 저장 때 같은 신고를 다시 계산한다.
- **금액:** LDA 는 신고서당 총액 하나뿐이다. 법안별 지출로 쓰지 않는다. 자체 신고액과 대행사 신고액은 겹칠 수 있어
  합치지 않는다. 정정 신고는 같은 의뢰인·대행사·분기의 최신본만 쓴다.
- 화면: 법안 상세의 「이 법안에 로비한 기업·단체」, `로비·사안 › 법안별 로비 기업·금액`.

## 신고서 상세는 열 때 lda.gov 에서 (2027-01-01, 사용자)

목록은 저장된 요약과 원문 링크, 상세는 `/api/us/lobbying/filings/<uuid>` 가 lda.gov 에서 그때 읽는다(KV 7일 보관,
익명 한도 분당 15회, `LDA_API_KEY` 가 있으면 사용). 실패하면 저장된 요약을 보여 준다.
`raw_payload` 를 줄이는 것은 이 화면이 안정된 뒤 사용자 확인을 받고 한다.
중복 이력 사본 424,046건은 2026-12-31 삭제(4,871건 유지).
