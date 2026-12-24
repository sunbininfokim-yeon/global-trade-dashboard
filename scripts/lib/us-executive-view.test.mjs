import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import * as view from '../../New for anti/policy-executive/view.mjs';

const dept = {id:'treasury', kind:'department', name_ko:'재무부', name_en:'Treasury', agency_ids:['fr-treasury-department'], counts:{reports:1,directives:1,directed:1,rules:1,legislation:1}, latest_report:'2026-11-04'};
const index = {generated_at:'2026-12-23T00:00:00+00:00', departments:[dept], report_types:{fiscal:'재정·국채', trade:'통상·대외'}, stages:{enacted:'법률 제정', reported:'위원회 통과'},
  status:{directives:{}, rules:{}, legislation:{}, reports:{}, sources:[]}, latest_reports:[], decisions:[], laws:[]};
view.useData(index);
const report = {id:'r', type:'fiscal', flagship:true, series:'분기 리펀딩 성명 QRA', title:'<b>Refunding</b>', url:'javascript:alert(1)', date:'2026-11-04', origin:'list', publisher:'Treasury', abstract:'Offering $125 billion.', abstract_source:'page'};
const data = {...dept, generated_at:index.generated_at, reports:[report],
  directives:[{id:'d', kind:'eo', eo_number:14257, title:'Order', signed:'2026-01-01', url:'https://www.federalregister.gov/x', role:'directed', evidence:'The Secretary of the Treasury shall act.', budget:[], others:[], rules:2}],
  rules:[{id:'x', kind:'rule', title:'Rule', abstract:null, published:'2026-02-01', url:'https://www.federalregister.gov/y', significant:true, orders:[14257], agencies:['IRS']}],
  legislation:[{id:'119-hr-1', title:'Act', stage:'enacted', law:'119-1', date:'2026-03-01', role:'mentioned', evidence:'Treasury.', budget:[{text:'$5 million', amounts:['$5 million']}], others:[], basis:'crs_summary', url:'https://www.congress.gov/z'}],
  budget:{actual:{fy:2026, through:'2026-09', complete:true, value:1.58e12, prior:1.46e12}}};

test('report card escapes text and refuses non-https links', () => {
  const html = view.departmentMarkup(data);
  assert.ok(html.includes('&lt;b&gt;Refunding'));
  assert.ok(!html.includes('javascript:'));
  assert.ok(html.includes('분기 리펀딩 성명 QRA') && html.includes('Offering $125 billion.'));
});
test('missing abstract is said, not invented', () => {
  assert.match(view.departmentMarkup({...data, reports:[{...report, abstract:null}]}), /초록을 확보하지 못했습니다/);
});
test('a letter in the Congressional Record is not presented as the report itself', () => {
  const html = view.departmentMarkup({...data, reports:[{...report, origin:'record', abstract_source:'record', url:'https://www.govinfo.gov/x'}]});
  assert.match(html, /의회기록에는 제출 사실만 실리고 보고서 원문은 없습니다/);
  assert.ok(!html.includes('>원문'));
});
test('every tab renders its evidence', () => {
  assert.match(view.departmentMarkup(data, {tab:'directives'}), /shall act[\s\S]*data-ux-id="14257"/);
  assert.match(view.departmentMarkup(data, {tab:'rules'}), /근거 EO 14257/);
  assert.match(view.departmentMarkup(data, {tab:'legislation'}), /P\.L\. 119-1[\s\S]*\$5 million/);
  assert.match(view.departmentMarkup(data, {tab:'budget'}), /\$1\.58조[\s\S]*\+8\.2%/);
});
test('filters', () => {
  assert.equal(view.filterRows('reports', data.reports, 'trade').length, 0);
  assert.equal(view.filterRows('rules', data.rules, 'order').length, 1);
  assert.equal(view.filterRows('legislation', data.legislation, 'open').length, 0);
});
test('agency ids and short ids both resolve', () => {
  assert.equal(view.departmentFor('fr-treasury-department').id, 'treasury');
  assert.equal(view.departmentFor('fr-unknown'), null);
});
test('money format', () => {
  assert.equal(view.usd(13_555_000_000), '$136억');
  assert.equal(view.usd(-746_000_000), '−$7억');
  assert.equal(view.change(5, 0), '');
});
test('policy.js mounts the board, the department and the order impact', () => {
  const js = readFileSync(new URL('../../New for anti/policy.js', import.meta.url), 'utf8');
  for (const call of ['mountBoard(', 'mountDepartment(', 'mountOrder(', "department: viewDepartment"]) assert.ok(js.includes(call), call);
});
