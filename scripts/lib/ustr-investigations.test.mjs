import test from 'node:test';
import assert from 'node:assert/strict';
import {INVESTIGATIONS,investigation,listInvestigations,relatedInvestigations,upcoming,CHECKED_ON,INDEX_CHECKED_ON,matchesQuery,searchInvestigation,easternCalendarDay} from '../../New for anti/policy-investigations/catalog.mjs';
import {listMarkup,detailMarkup,markup,mount} from '../../New for anti/policy-investigations/view.mjs';
const allowed=url=>{const u=new URL(url);return u.protocol==='https:'&&['ustr.gov','www.ustr.gov','www.govinfo.gov','www.federalregister.gov','public-inspection.federalregister.gov'].includes(u.hostname);};
test('reviewed cases have distinct identities, bounded coverage and primary-source stage evidence',()=>{
  assert.equal(INVESTIGATIONS.length,18);assert.equal(new Set(INVESTIGATIONS.map(c=>c.id)).size,18);
  for(const c of INVESTIGATIONS){
    assert.match(c.id,/^[a-z0-9-]+$/);assert.ok(c.summary&&c.finding&&c.action);assert.ok(['tracking','action','suspended','history','petitions'].includes(c.group));
    if(c.initiated)assert.ok(c.initiated<=c.updated);
    if(c.updated)assert.ok(c.updated<=(c.checkedOn||CHECKED_ON));
    assert.match(c.checkedOn||CHECKED_ON,/^\d{4}-\d{2}-\d{2}$/);
    for(const d of c.documents)assert.ok(allowed(d.url));
    for(const s of [...c.investigation,...c.measures]){
      assert.ok(['confirmed','scheduled','unknown','partial','suspended'].includes(s.state));
      if(s.state!=='unknown')assert.ok(allowed(s.source));
      if(s.state==='scheduled')assert.ok(s.date);
    }
    assert.equal(c.rate_pct,undefined);assert.equal(c.calculation_ready,undefined);
  }
});
test('investigation follow-up is separated from action and suspension; proposal does not fill missing stages',()=>{
  assert.equal(listInvestigations().length,5);assert.equal(listInvestigations('measures').length,4);assert.equal(listInvestigations('all').length,18);
  const excess=investigation('structural-excess-capacity');assert.equal(excess.countries.length,16);
  assert.equal(excess.countries.filter(c=>c.state==='조치안 관보 발행').length,14);
  assert.deepEqual(excess.countries.filter(c=>c.state==='판정 미확인').map(c=>c.name),['노르웨이','멕시코']);
  const countrySources = excess.countries.flatMap(country => [country.report, country.proposal].filter(Boolean));
  assert.equal(new Set(countrySources).size, 28);
  assert.ok(countrySources.every(allowed));
  assert.ok(excess.countries.filter(country => country.state === '판정 미확인').every(({ report, proposal }) => !report && !proposal));
  assert.match(detailMarkup(excess.id), /한국 · 조치안 관보 발행/);
  assert.match(detailMarkup(excess.id), /일본 · 조치안 관보 발행/);
  assert.equal(excess.investigation.at(-1).state,'partial');
  assert.ok(excess.measures.filter(s=>['최종 조치','발효'].includes(s.label)).every(s=>s.state==='unknown'));
  assert.match(detailMarkup(excess.id),/2027-01-05/);assert.match(detailMarkup(excess.id),/USTR-2026-0741/);
});
test('elapsed dates never mark a future hearing held or lift a suspension',()=>{
  const before=JSON.stringify(INVESTIGATIONS),c=investigation('china-maritime');
  assert.equal(upcoming(c,'2027-01-11').length,0);assert.equal(c.group,'suspended');
  assert.equal(investigation('structural-excess-capacity').measures.find(s=>s.label==='조치안 공청회 시작').state,'scheduled');
  assert.equal(JSON.stringify(INVESTIGATIONS),before);
  assert.match(detailMarkup(c.id),/재개·연장은 별도 확인/);
  const labor=investigation('forced-labor-import-ban');
  assert.equal(labor.updated,'2026-07-28');assert.equal(labor.measures[1].date,'2026-07-24');
});
test('cards search across issues and industries, paginate and escape untrusted query strings',()=>{
  assert.equal((listMarkup().match(/data-ui-case=/g)||[]).length,5);
  assert.equal((listMarkup({filter:'all',query:'반도체'}).match(/data-ui-case=/g)||[]).length,2);
  const first=listMarkup({filter:'all'}),second=listMarkup({filter:'all',page:2});
  assert.equal((first.match(/data-ui-case=/g)||[]).length,6);assert.equal((second.match(/data-ui-case=/g)||[]).length,6);
  const third=listMarkup({filter:'all',page:3});
  const ids=h=>[...h.matchAll(/data-ui-case="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set([...ids(first),...ids(second),...ids(third)]).size,18);
  const bad=listMarkup({query:'"><script>alert(1)</script>'});assert.ok(!bad.includes('<script>'));assert.match(bad,/검색 조건에 맞는 수록 사건 없음/);
  assert.match(detailMarkup('missing'),/수록되지 않은 사건/);
  assert.match(first,/자동 갱신은 아직 연결되지 않았습니다/);
});
test('mounted case navigation and return preserve filters/search and dispose event handlers',()=>{
  const callbacks={},focus={focus(){},setSelectionRange(){}},root={innerHTML:'',contains:()=>true,querySelector:()=>focus,addEventListener(type,fn,{signal}){callbacks[type]=fn;signal.addEventListener('abort',()=>delete callbacks[type]);}};
  const navigations=[],dispose=mount(root,{navigate:(...a)=>navigations.push(a)});
  const click=dataset=>{const button={dataset,hasAttribute:a=>a==='data-ui-filter'?Boolean(dataset.uiFilter):a==='data-ui-case'?Boolean(dataset.uiCase):a==='data-ui-back'?Boolean(dataset.back):false};callbacks.click({target:{closest:()=>button}});};
  click({uiFilter:'all'});callbacks.input({target:{value:'반도체',selectionStart:3,hasAttribute:a=>a==='data-ui-search'}});
  click({uiCase:'china-semiconductors'});assert.deepEqual(navigations.at(-1),['investigations','china-semiconductors']);
  dispose();assert.deepEqual(Object.keys(callbacks),[]);
  assert.match(markup(),/value="반도체"/);assert.equal((markup().match(/data-ui-case=/g)||[]).length,2);
  const disposeBack=mount(root,{id:'china-semiconductors',navigate:(...a)=>navigations.push(a)});click({back:true});assert.deepEqual(navigations.at(-1),['investigations']);disposeBack();
});

test('history and petitions extend index coverage without implying live investigations or dates',()=>{
  assert.equal(listInvestigations('history').length,6);assert.equal(listInvestigations('petitions').length,3);
  assert.equal(listInvestigations('measures').length,4);
  for(const c of listInvestigations('petitions')){
    assert.equal(c.initiated,null);assert.equal(c.updated,null);assert.equal(c.events.length,0);
    assert.ok(c.investigation.some(s=>s.label==='조사 개시'&&s.state==='unknown'));
    assert.match(detailMarkup(c.id),/조사 개시일 미확인/);assert.ok(!detailMarkup(c.id).includes('>null<'));
  }
  assert.match(investigation('china-fentanyl-petition').status,/철회/);
  const tech=investigation('china-technology-transfer');assert.equal(tech.initiated,'2017-08-18');assert.equal(tech.documents[0].date,'2017-08-24');
  assert.match(detailMarkup('china-technology-transfer'),/폐지됐다는 뜻이 아닙니다/);
  assert.match(listMarkup({filter:'history'}),/과거 개시는 종결과 같은 뜻이 아닙니다/);
});
test('text search requires every comma/space term and includes named economies, aliases and dockets',()=>{
  const excess=investigation('structural-excess-capacity');
  assert.ok(matchesQuery(excess,'싱가포르, 제조업'));assert.ok(matchesQuery(excess,'ＵＳＴＲ－２０２６－０７３４'));
  assert.ok(!matchesQuery(excess,'싱가포르, 쇠고기'));assert.ok(matchesQuery(excess,''));
  assert.ok(matchesQuery(investigation('digital-services-taxes'),'dst, 인도'));assert.ok(matchesQuery(investigation('korea-coupang-petition'),'Coupang'));
  assert.match(listMarkup({query:'쿠팡'}),/검색 조건에 맞는 수록 사건 없음/);
  assert.match(listMarkup({filter:'all',query:'쿠팡'}),/data-ui-case="korea-coupang-petition"/);
  assert.match(listMarkup(),/임베딩·원문 전체 검색은 아닙니다/);
});

test('administration filters use investigation initiation and search can match a later published modification', () => {
  const list = listMarkup({ filter: 'history', period: 'trump-1', query: '중국, 2024-21217' });
  assert.match(list, /data-ui-case="china-technology-transfer"/);
  assert.match(list, /value="trump-1" selected/);
  assert.doesNotMatch(listMarkup({ filter: 'all', period: 'biden', query: '2024-21217' }), /data-ui-case=/);
  assert.doesNotMatch(listMarkup({ filter: 'history', period: 'since-2017' }), /data-ui-case="eu-beef"/);
  assert.match(listMarkup({ filter: 'history' }), /data-ui-case="eu-beef"/);
  assert.doesNotMatch(listMarkup({ filter: 'petitions', period: 'trump-2' }), /data-ui-case=/);
});

test('Brazil notice publication and comment opening do not imply a final modification', () => {
  const brazil = investigation('brazil-trade-practices');
  assert.equal(brazil.updated, '2026-11-30');
  assert.ok(brazil.events.some(event => event.date === '2026-11-27'));
  assert.ok(brazil.documents.some(doc => doc.url.endsWith('/2026-24231.htm')));
  assert.ok(brazil.documents.some(doc => doc.url.endsWith('/2026-14542.htm')));
  assert.equal(brazil.measures.find(step=>step.label==='기존 조치 적용일').date,'2026-07-22');
  assert.equal(brazil.measures.at(-1).state, 'unknown');
  assert.deepEqual(upcoming(brazil, '2026-12-03').map(deadline => deadline.date), ['2026-12-07', '2026-12-30', '2027-01-14']);
});

test('14 published proposals preserve docket conflicts and do not imply tariffs in force', () => {
  const latest = investigation('structural-excess-capacity');
  const filings = latest.countries.map(country => country.filing).filter(Boolean);
  assert.equal(new Set(filings.map(({number}) => number)).size, 14);
  const korea = latest.countries.find(({name}) => name === '한국');
  assert.equal(korea.filing.number, '2026-24555');
  assert.ok(filings.every(({number,url,date}) =>
    allowed(url) && new URL(url).pathname === `/content/pkg/FR-${date}/html/${number}.htm` && date === '2026-12-03'));
  assert.equal(new Set(filings.map(({commentDocket}) => commentDocket)).size, 14);
  assert.deepEqual(latest.countries.filter(({filing})=>filing?.conflictingHearingDocket).map(({name})=>name).sort(),
    ['베트남','싱가포르','일본','캄보디아']);
  assert.ok(latest.countries.filter(({state})=>state==='판정 미확인').every(({filing})=>!filing));
  const result = listMarkup({ query:'2026-24558', asOf:'2026-12-03' });
  assert.match(result, /제조업 구조적 과잉생산/);
  const detail = detailMarkup(latest.id);
  assert.match(detail, /발행본 2026-24555/);
  assert.match(detail, /FR-2026-12-03\/pdf\/2026-24555\.pdf/);
  assert.doesNotMatch(detail, /12월 3일 발행 예정/);
  assert.match(detail, /공고 내 불일치 · ADDRESSES USTR-2026-0741 \/ VIII절 USTR-2026-0733/);
  assert.match(detail, /최대 15%.*최대 25%/);
  assert.equal(latest.measures.at(-1).state,'unknown');
});

test('forced-labor rates preserve four modes and country-specific annexes', () => {
  const labor = investigation('forced-labor-import-ban');
  assert.equal(new Set(labor.countries.map(({name})=>name)).size, 60);
  const get = name => labor.countries.find(row=>row.name===name).tariff;
  assert.deepEqual(get('한국'), {method:'mfn-total', rate:12.5, annexes:['A'], textileTrq:false});
  assert.deepEqual(get('대만'), {method:'mfn-total', rate:10, annexes:['A','K'], textileTrq:false});
  assert.deepEqual(get('중국'), {method:'additional', rate:12.5, annexes:['A'], textileTrq:false});
  assert.deepEqual(get('과테말라'), {method:'additional', rate:10, annexes:['A','G','O'], textileTrq:false});
  assert.equal(labor.countries.filter(({tariff})=>tariff.textileTrq).length, 4);
  assert.ok(matchesQuery(labor,'파키스탄'));
  assert.match(detailMarkup(labor.id), /차액을 부과/);
});

test('country plus notice reference resolves within the same published notice', () => {
  const c = investigation('structural-excess-capacity');
  for (const query of ['일본, USTR-2026-0734', '태국, 2026-24555', '멕시코, USTR-2026-0741', '2026-24555, USTR-2026-0733']) {
    assert.deepEqual(searchInvestigation(c, query), {matches:false, countryNoticeMismatch:true});
    assert.match(listMarkup({query}), /같은 경제체의 공고에서 국가와 문서번호·도켓이 일치하는 결과가 없습니다/);
  }
  assert.deepEqual(searchInvestigation(c, '일본，USTR–2026–0733'), {matches:true, country:'일본'});
  assert.deepEqual(searchInvestigation(c, '2026-24555'), {matches:true, country:'한국'});
  assert.ok(matchesQuery(c, '일본, USTR-2026-0067'), 'shared initial docket belongs to the case');
  assert.ok(matchesQuery(c, '일본, 한국'), 'case search can compare countries without a document reference');
  assert.match(detailMarkup(c.id, {query:'일본, USTR-2026-0733'}), /option value="일본" selected/);
  const digital = investigation('digital-services-taxes');
  assert.ok(matchesQuery(digital, '인도, 2021-26198'));
  assert.equal(matchesQuery(digital, '인도, 2021-26116'), false);
});

test('Vietnam extension records an effective date, a publication date and a new determination deadline', () => {
  const c = investigation('vietnam-ip');
  assert.equal(c.investigation.find(step => step.label === '조사 기간 연장').date, '2026-11-03');
  assert.equal(c.updated, '2026-11-10');
  assert.equal(upcoming(c, '2026-12-04')[0].date, '2027-02-28');
  assert.equal(c.measures.at(-1).state, 'unknown');
});

test('digital services outcomes distinguish seven terminated actions from four terminated investigations', () => {
  const digital = investigation('digital-services-taxes');
  assert.equal(digital.countries.length, 11);
  assert.equal(digital.countries.filter(({state})=>state==='미국 301조 조치 종료').length, 7);
  assert.equal(digital.countries.filter(({state})=>state==='미국 301조 조사 종료').length, 4);
  assert.ok(digital.countries.every(({source})=>allowed(source)));
  assert.equal(digital.countries.find(({name})=>name==='인도').date,'2021-11-28');
  assert.equal(digital.documents.find(({url})=>url.endsWith('2021-26198.htm')).date,'2021-12-02');
  assert.match(detailMarkup(digital.id), /튀르키예 종료 공고/);
});

test('New York date rollover moves a deadline to prior schedules without implying it occurred', () => {
  assert.equal(easternCalendarDay(new Date('2027-01-10T04:59:00Z')), '2027-01-09');
  assert.equal(easternCalendarDay(new Date('2027-01-10T05:00:00Z')), '2027-01-10');
  const id = 'china-technology-transfer';
  assert.match(listMarkup({filter:'history',query:'2026-22925',asOf:'2027-01-09'}), /오늘 일정 2027-01-09/);
  assert.doesNotMatch(listMarkup({filter:'history',query:'2026-22925',asOf:'2027-01-10'}), /오늘 일정 2027-01-09/);
  assert.match(detailMarkup(id,{asOf:'2027-01-10'}), /지난 공고 일정 · 후속 확인 필요 \(1\)/);
  assert.equal(investigation(id).measures.at(-1).state,'unknown');
  assert.equal(investigation('china-maritime').group,'suspended');
});

test('case comparisons are reciprocal and distinguish official links from shared policy issues', () => {
  for (const current of INVESTIGATIONS) {
    const related = relatedInvestigations(current.id);
    assert.equal(new Set(related.map(item => item.case.id)).size, related.length);
    for (const item of related) {
      assert.notEqual(item.case.id, current.id);
      assert.ok(item.reason && allowed(item.source));
      const reciprocal = relatedInvestigations(item.case.id).find(other => other.case.id === current.id);
      assert.equal(reciprocal?.source, item.source);
      assert.equal(reciprocal?.kind, item.kind);
    }
  }
  const china = detailMarkup('china-technology-transfer');
  assert.match(china, /공식 문서에 명시된 연결/);
  assert.match(china, /data-ui-case="china-phase-one"/);
  assert.match(china, /쟁점 비교/);
  assert.doesNotMatch(detailMarkup('korea-coupang-petition'), /ustr-related-title/);
});

test('China tariff-offset relation links both decision stages and opens the linked China row', () => {
  const capacity = 'structural-excess-capacity';
  const labor = 'forced-labor-import-ban';
  const one = relatedInvestigations(capacity).find(({case: c}) => c.id === labor);
  assert.equal(one.economy, '중국');
  assert.equal(one.kind, 'documented');
  assert.ok(one.source.endsWith('/2026-24549.htm'));
  assert.equal(relatedInvestigations(labor)[0].case.id, capacity);
  const c = investigation(capacity);
  assert.deepEqual(c.pdfWatch.map(url => url.split('/').at(-1)).sort(), [
    '2026-24545.pdf', '2026-24549.pdf', '2026-24551.pdf', '2026-24555.pdf',
  ]);
  assert.equal(investigation(labor).pdfWatch[0].split('/').at(-1), '2026-15181.pdf');
  assert.match(detailMarkup(labor), /과잉생산 조치안 · 의견수렴 \/ 강제노동 최종 조치 · 통관 적용 공고/);
  assert.match(detailMarkup(capacity), /data-ui-case="forced-labor-import-ban" data-ui-economy="중국"/);
  const callbacks = {};
  const root = {contains:()=>true,querySelector:()=>null,addEventListener(type, fn){callbacks[type] = fn;}};
  let destination;
  const dispose = mount(root, {id:capacity, navigate(view, id){destination = [view, id];}});
  callbacks.click({target:{closest:()=>({
    dataset:{uiCase:labor,uiEconomy:'중국'},hasAttribute:key=>key==='data-ui-case',
  })}});
  assert.deepEqual(destination, ['investigations',labor]);
  assert.match(markup(labor), /option value="중국" selected/);
  dispose();
});
