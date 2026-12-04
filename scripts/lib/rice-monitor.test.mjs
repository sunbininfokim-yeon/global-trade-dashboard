import test from 'node:test';
import assert from 'node:assert/strict';
import { faoMarkup } from '../../New for anti/rice-monitor/view.mjs';

test('FAO commodity panel separates price observation from published supply forecasts', () => {
  const rice = faoMarkup();
  assert.match(rice, /112\.3p/);
  assert.match(rice, /2026년 10월 관측 · 2026-11-12 해설 발행/);
  assert.match(rice, /세계 수급 전망|세계 쌀 수급 전망/);
  assert.match(rice, /세계 교역 · 2027년/);
  assert.match(rice, /정미 환산/);
  assert.match(rice, /href="\/policy\/us\/agriculture">미국 농산물 정책/);
});
