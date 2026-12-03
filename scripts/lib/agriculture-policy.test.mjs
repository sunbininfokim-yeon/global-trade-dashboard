import test from 'node:test';
import assert from 'node:assert/strict';
import { agriculturePolicies, checkedOn, policyCategories, tradeOutlook } from '../../New for anti/agriculture-policy/data.mjs';
import { markup, mount } from '../../New for anti/agriculture-policy/view.mjs';

test('policy cards include primary evidence, category and a reviewed stage', () => {
  assert.equal(new Set(agriculturePolicies.map(record => record.id)).size, 9);
  for (const record of agriculturePolicies) {
    assert.ok(record.status && record.scope && policyCategories[record.category]);
    assert.match(record.date, /^\d{4}-\d{2}-\d{2}$/);
    assert.ok(record.date <= checkedOn);
    assert.ok(record.sources.length);
    for (const { url } of record.sources) {
      const link = new URL(url);
      assert.equal(link.protocol, 'https:');
      assert.ok(['www.fsa.usda.gov','www.govinfo.gov','ustr.gov','www.ustr.gov','www.whitehouse.gov'].includes(link.hostname));
    }
  }
  const sugar = agriculturePolicies.find(record => record.id === 'sugar-modification');
  assert.match(sugar.status, /의견수렴 · 최종 조치 미확인/);
  assert.match(markup(), /href="\/policy\/us\/ustr\/brazil-trade-practices"/);
});

test('trade reports separate fiscal actuals from forecasts and include both directions', () => {
  const html = markup();
  assert.match(html, /미국 농산물 정책/);
  assert.match(html, /2026 실적.*2027 전망/);
  assert.match(html, /<caption>수출<\/caption>[\s\S]*181\.2[\s\S]*188\.5/);
  assert.match(html, /<caption>수입<\/caption>[\s\S]*204\.5[\s\S]*213\.5/);
  assert.equal(tradeOutlook.exports.find(record => record.label === '대두').forecast, 23.8);
  assert.match(html, /설탕·열대산품/);
});

test('policy filter changes only the category list and disposes when leaving the view', () => {
  const select = new EventTarget();
  const list = { innerHTML: '' };
  const root = { querySelector: key => key === '[data-ag-policy-category]' ? select : list };
  const cleanup = mount(root);
  select.value = 'imports';
  select.dispatchEvent(new Event('change'));
  assert.match(list.innerHTML, /설탕 수입관세 변경안/);
  assert.doesNotMatch(list.innerHTML, /수확기 연료비 지원 지급률/);
  select.value = 'all';
  select.dispatchEvent(new Event('change'));
  assert.match(list.innerHTML, /수확기 연료비 지원 지급률/);
  const previous = list.innerHTML;
  cleanup();
  select.value = 'exports';
  select.dispatchEvent(new Event('change'));
  assert.equal(list.innerHTML, previous);
});
