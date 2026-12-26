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
test('a focus area lists its topics, filters by them and says which feeds failed', () => {
  const focus = {id:'mining', dept:null, name_ko:'광산·핵심광물', name_en:'Mining', counts:{reports:2, directives:0, rules:0, legislation:0}, latest_report:'2026-12-01',
    topics:[{id:'copper', name_ko:'구리', count:1}, {id:'coal', name_ko:'석탄', count:1}], sources:{total:2, failed:1}};
  view.useData({...index, focus:[focus]});
  assert.match(view.boardMarkup(), /중심 분야[\s\S]*data-ux-dept="mining" data-ux-topic="copper"[\s\S]*이번 실패 1곳/);
  assert.equal(view.titleFor('mining'), '광산·핵심광물');
  const page = {...focus, kind:'focus', generated_at:index.generated_at, directives:[], rules:[], legislation:[],
    sources:[{id:'a', name:'USGS', url:'https://www.usgs.gov/', count:3, ok:true}, {id:'b', name:'MSHA', url:null, count:0, ok:false}],
    reports:[{...report, id:'1', dept:'treasury', topic:'copper', title:'Copper survey'}, {...report, id:'2', dept:'treasury', topic:'coal', title:'Coal report'}]};
  const html = view.departmentMarkup(page, {filter:'topic:copper'});
  assert.ok(html.includes('Copper survey') && !html.includes('Coal report'));
  assert.ok(!html.includes('data-ux-tab="budget"'));
  assert.match(html, /이번 실패 1곳[\s\S]*실패<\/span> MSHA/);
  view.useData(index);
});

test('reports for Congress and testimony share a tab apart from reports', () => {
  const sent = {...report, id:'c', title:'CFIUS Annual Report to Congress', url:'https://home.treasury.gov/c'};
  const heard = {id:'i2', person:'scott-bessent', kind:'testimony', title:'Bessent testifies before Senate Finance', outlet:'C-SPAN', date:'2026-12-01', url:'https://www.c-span.org/x', direct:true};
  const page = {...data, congress:[sent], voices:{people:[{id:'scott-bessent', name:'Scott Bessent', office:'재무장관'}], counts:{posts:0, interviews:0}, posts:[], interviews:[], testimony:[heard]}};
  assert.ok(!view.departmentMarkup(page).includes('CFIUS'));
  const html = view.departmentMarkup(page, {tab:'congress'});
  assert.match(html, /의회 보고·증언 <span>2<\/span>/);
  assert.match(html, /의회 증언[\s\S]*Bessent testifies[\s\S]*CFIUS/);
  assert.ok(!view.departmentMarkup(page, {tab:'congress', filter:'testimony'}).includes('CFIUS'));
});

test('officials: account links, posts and interviews have their own tabs', () => {
  const people = [{id:'scott-bessent', rank:'secretary', name:'Scott Bessent', office:'재무장관', x:'SecScottBessent', posts:1, interviews:1, basis:{label:'공식 약력', url:'https://home.treasury.gov/'}},
    {id:'erin-browne', rank:'bureau', name:'Erin Browne', office:'국제문제 차관', agency_x:'USTreasury', posts:0, interviews:0, basis:null}];
  const post = {id:'x1', person:'scott-bessent', handle:'SecScottBessent', text:'<i>Real GDP</i>', ko:'실질 GDP', at:'2026-12-21T15:30:00+00:00', url:'https://x.com/SecScottBessent/status/1'};
  const talk = {id:'i1', person:'scott-bessent', kind:'interview', title:'Bessent tells CNBC', outlet:'CNBC', date:'2026-12-20', url:'https://news.google.com/x', direct:false};
  const voices = {generated_at:index.generated_at, counts:{people:2, posts:1, interviews:1}, people, posts:[post], interviews:[talk]};
  const html = view.departmentMarkup({...data, voices}, {tab:'posts'});
  assert.match(html, /https:\/\/x\.com\/SecScottBessent"[\s\S]*본인 계정 미확인[\s\S]*기관 @USTreasury[\s\S]*재직 재확인 필요/);
  assert.ok(html.includes('2026-12-22 00:30') && html.includes('&lt;i&gt;Real GDP') && !html.includes('<i>'));
  assert.match(view.departmentMarkup({...data, voices}, {tab:'interviews'}), /Bessent tells CNBC[\s\S]*구글 뉴스 경유/);
  assert.ok(!view.departmentMarkup({...data, voices:null}).includes('data-ux-tab="posts"'));
  const latest = {posts:[{...post, name:'Scott Bessent', office:'재무장관', dept:'treasury'}], interviews:[{...talk, name:'Scott Bessent', office:'재무장관', dept:'treasury'}], status:{}};
  view.useData(index, latest);
  assert.match(view.boardMarkup(), /대통령·장관·부장관·국장급 발언[\s\S]*data-ux-open-tab="posts"[\s\S]*data-ux-open-tab="interviews"/);
  view.useData(index);
  assert.ok(!view.boardMarkup().includes('국장급 발언'));
});

test('X reports have their own tab: one or two articles a subject, the post itself when it is held', () => {
  const story = {id:'s', person:'scott-bessent', name:'Scott Bessent', office:'재무장관', dept:'treasury', date:'2026-12-23', last:'2026-12-24', outlets:5,
    post:{handle:'SecScottBessent', text:'<i>Truce</i> extended.', ko:'휴전 연장.', at:'2026-12-23T10:00:00+00:00', url:'https://x.com/SecScottBessent/status/1'},
    articles:[{title:'Truce extended', ko:'미중 휴전 연장', outlet:'Reuters', date:'2026-12-23', url:'https://r.example/1'}]};
  const xnews = {generated_at:index.generated_at, days:90, stories:[story]};
  const html = view.departmentMarkup({...data, xnews}, {tab:'xnews'});
  assert.match(html, /트위터\(X\) 보도 <span>1<\/span>/);
  assert.ok(html.includes('미중 휴전 연장') && html.includes('외 4곳 보도') && html.includes('&lt;i&gt;Truce') && html.includes('https://x.com/SecScottBessent/status/1'));
  assert.ok(!view.departmentMarkup(data).includes('data-ux-tab="xnews"'));
  assert.match(view.boardMarkup({}, index, {posts:[], interviews:[], status:{}}, xnews), /트위터\(X\) 글을 다룬 보도[\s\S]*data-ux-open-tab="xnews"/);
});
