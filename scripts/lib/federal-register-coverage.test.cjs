'use strict';

const assert = require('node:assert/strict');
const { test } = require('node:test');
const { backfill } = require('../backfill-federal-register-coverage');
const { archiveRows, documentType, sourceRow } = require('./federal-register-coverage');
const { sourceLoader } = require('./policy-search-source');

const proclamation = {
  archive_type: 'PROCLA', document_number: '2026-16400', publication_date: '2026-08-11',
  title: 'Adjusting Imports of Polysilicon and Its Derivatives Into the United States',
  proclamation_number: '11052', signing_date: '2026-08-06', scope_evidence: 'under section 232',
};
const notice = {
  archive_type: 'NOTICE', document_number: '2026-22726', publication_date: '2026-11-06',
  title: 'Application Process To Waive the Import Qualification Criteria for Polysilicon',
  abstract: 'Waiver process under Proclamation 11052.',
  cited_proclamation_numbers: ['11052'],
};

test('관보 표시 이름을 분류하고 포고문 번호를 제목에 보존한다', () => {
  assert.equal(documentType({}, { type: 'Proposed Rule' }), 'PRORULE');
  assert.equal(sourceRow({}, { type: 'Presidential Document', subtype: 'Executive Order' }), null);
  const row = sourceRow({}, { ...proclamation, type: 'Presidential Document', subtype: 'Proclamation' });
  assert.equal(row.document_type, 'PROCLAMATION');
  assert.match(row.title, /^Proclamation 11052/);
  assert.equal(row.raw_source.signing_date, '2026-08-06');
  assert.equal(row.publication_date, '2026-08-11');
});

test('공식 검색 결과의 BIS 시행 공고는 수집하고 일반 FTZ 공고는 제외한다', () => {
  const item = { type: 'Notice', discoveryTerm: '"section 232"' };
  const row = sourceRow(item, notice);
  assert.equal(row.document_type, 'NOTICE');
  assert.deepEqual(row.raw_source.cited_proclamation_numbers, ['11052']);
  assert.equal(sourceRow(item, { ...notice, title: 'Foreign-Trade Zone (FTZ) 7' }), null);
  assert.equal(sourceRow({ type: 'Notice' }, notice), null);
});

test('백필 기본 모드는 대조만 하고 적용 모드는 문서번호로 누락분만 추가한다', async () => {
  const rows = archiveRows([proclamation, notice, notice]);
  const get = async () => [{ document_number: proclamation.document_number }];
  const upsert = async (table, batch, key, prefer) => {
    assert.equal(table, 'regulations');
    assert.equal(key, 'document_number');
    assert.match(prefer, /ignore-duplicates/);
    assert.deepEqual(batch.map(row => row.document_number), [notice.document_number]);
    return batch;
  };
  const dry = await backfill(rows, { apply: false, get, upsert: assert.fail });
  assert.equal(dry.candidates, 2);
  assert.equal(dry.present, 1);
  assert.equal(dry.inserted, 0);
  assert.equal(dry.missing[0].source_url, 'https://www.govinfo.gov/content/pkg/FR-2026-11-06/html/2026-22726.htm');
  const applied = await backfill(rows, { apply: true, get, upsert });
  assert.equal(applied.inserted, 1);
});

test('검색 색인은 공고의 명시적 포고문 인용을 관보 문서와 연결한다', async () => {
  const [parent, child] = archiveRows([proclamation, notice]);
  const get = async (_, query) => {
    if (query.document_type) {
      assert.equal(query['raw_source->>proclamation_number'], 'in.(11052)');
      return [{ regulation_id: parent.regulation_id, proclamation_number: '11052' }];
    }
    return [query.regulation_id === `eq.${parent.regulation_id}` ? parent : child];
  };
  const loader = sourceLoader({
    cacheDir: '/unused-policy-search-test-cache',
    get,
    gate: async () => { throw Object.assign(new Error('No text in this fixture'), { status: 404 }); },
  });
  const indexed = await loader.document('regulation', child.regulation_id);
  assert.deepEqual(indexed.references, [{ target_type: 'regulation', target_id: parent.regulation_id, citation: 'Proclamation 11052' }]);
  assert.equal(indexed.evidence_parts.find(part => part.field === 'cited_document').source_url, parent.federal_register_url);
});
