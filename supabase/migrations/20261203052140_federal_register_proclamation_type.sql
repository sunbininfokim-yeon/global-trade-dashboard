-- 포고문을 관보 원래 문서 유형으로 저장하고 기존 정책 검색 트리거를 사용한다.
alter table public.regulations
  drop constraint if exists regulations_document_type_check,
  add constraint regulations_document_type_check
    check (document_type in ('RULE', 'PRORULE', 'NOTICE', 'OTHER', 'PROCLAMATION'));
