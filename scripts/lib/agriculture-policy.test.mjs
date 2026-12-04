import test from 'node:test';
import assert from 'node:assert/strict';
import { agriculturePolicies, checkedOn, policyCategories, tradeOutlook } from '../../New for anti/agriculture-policy/data.mjs';
import { stateNames, statePolicies, stateTrade } from '../../New for anti/agriculture-policy/states.mjs';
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

test('state regulations distinguish the jurisdiction, federal evidence and relevant dates', () => {
  assert.deepEqual(statePolicies.map(({state}) => state), ['CA', 'CA', 'TX']);
  assert.ok(statePolicies.every(item => stateNames[item.state] && item.applies && item.status && item.next && item.sources.length));
  const federal = markup();
  const states = markup('states');
  assert.match(federal, /aria-pressed="true">연방/);
  assert.match(states, /aria-pressed="true">주별/);
  assert.match(states, /H\.R\. 7567 하원 통과본/);
  assert.match(states, /datetime="2027-02-01"/);
  assert.match(states, /텍사스 밖 통관항/);
  assert.match(states, /USDA 멕시코산 생우 검역/);
  assert.doesNotMatch(states, /2027 전망/);
});

test('state filter updates the regulations and both trade series with distinct reporting bases', () => {
  const select = new EventTarget();
  const content = { innerHTML: '' };
  const root = { querySelector: key => key === '[data-ag-state-select]' ? select : content };
  const cleanup = mount(root, 'states');
  select.value = 'TX';
  select.dispatchEvent(new Event('change'));
  assert.match(content.innerHTML, /멕시코산 생우의 텍사스 반입/);
  assert.doesNotMatch(content.innerHTML, /Proposition 12|캘리포니아/);
  assert.match(content.innerHTML, /생산지 기준 수출 추정치[\s\S]*6,828\.9[\s\S]*2025년 1~12월/);
  assert.match(content.innerHTML, /수출 출발주·수입 목적주 기준 교역 사례[\s\S]*수출 · 한국[\s\S]*139\.7[\s\S]*2026 미국 회계연도 3분기/);
  assert.equal(stateTrade.shipments.rows.find(({state,direction}) => state==='TX' && direction==='수입').dollars, 175917022);
  select.value = 'CA';
  select.dispatchEvent(new Event('change'));
  assert.match(content.innerHTML, /Proposition 12/);
  assert.doesNotMatch(content.innerHTML, /텍사스/);
  cleanup();
  select.value = 'all';
  select.dispatchEvent(new Event('change'));
  assert.doesNotMatch(content.innerHTML, /텍사스/);
});
