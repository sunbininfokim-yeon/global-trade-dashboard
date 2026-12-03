import test from 'node:test';
import assert from 'node:assert/strict';
import { faoMarkup, policyMarkup } from '../../New for anti/rice-monitor/view.mjs';

test('FAO commodity panel separates price observation from published supply forecasts', () => {
  const rice = faoMarkup();
  assert.match(rice, /112\.3p/);
  assert.match(rice, /2026년 10월 관측 · 2026-11-12 해설 발행/);
  assert.match(rice, /세계 수급 전망|세계 쌀 수급 전망/);
  assert.match(rice, /세계 교역 · 2027년/);
  assert.match(rice, /정미 환산/);
  assert.match(rice, /href="\/policy\/us\/rice-trade"/);
});

test('U.S. trade shows forecasts, reported imports, commitments, and official policy as separate records', () => {
  const rice = policyMarkup();
  assert.match(rice, /수입 전망<\/h4><p><strong>49\.8백만 cwt/);
  assert.match(rice, /수출 전망<\/h4><p><strong>78\.0백만 cwt/);
  assert.match(rice, /미국 수입 실적<\/h4><p><strong>7\.4백만 cwt/);
  assert.match(rice, /미국 수출 계약·선적 합계<\/h4><p><strong>33백만 cwt/);
  assert.match(rice, /미선적 판매 계약 포함/);
  assert.match(rice, /일회성 지원 지급률 발표/);
  assert.match(rice, /href="\/rice"/);
});
