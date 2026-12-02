import test from 'node:test';
import assert from 'node:assert/strict';
import {INVESTIGATIONS,investigation,listInvestigations,upcoming,CHECKED_ON} from '../../New for anti/policy-investigations/catalog.mjs';
import {listMarkup,detailMarkup,markup,mount} from '../../New for anti/policy-investigations/view.mjs';
const allowed=url=>{const u=new URL(url);return u.protocol==='https:'&&['ustr.gov','www.ustr.gov','www.govinfo.gov'].includes(u.hostname);};
test('reviewed cases have distinct identities, bounded coverage and primary-source stage evidence',()=>{
  assert.equal(INVESTIGATIONS.length,9);assert.equal(new Set(INVESTIGATIONS.map(c=>c.id)).size,9);
  for(const c of INVESTIGATIONS){
    assert.match(c.id,/^[a-z0-9-]+$/);assert.ok(c.summary&&c.finding&&c.action);assert.ok(['tracking','action','suspended'].includes(c.group));
    assert.ok(c.initiated<=c.updated && c.updated<=CHECKED_ON);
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
  assert.equal(listInvestigations().length,5);assert.equal(listInvestigations('measures').length,4);assert.equal(listInvestigations('all').length,9);
  const excess=investigation('structural-excess-capacity');assert.equal(excess.countries.length,16);
  assert.equal(excess.countries.filter(c=>c.state==='판정·조치안 발표').length,14);
  assert.deepEqual(excess.countries.filter(c=>c.state==='판정 미확인').map(c=>c.name),['노르웨이','멕시코']);
  assert.equal(excess.investigation.at(-1).state,'partial');
  assert.ok(excess.measures.filter(s=>['최종 조치','발효'].includes(s.label)).every(s=>s.state==='unknown'));
  assert.match(detailMarkup(excess.id),/2027-01-05/);assert.match(detailMarkup(excess.id),/USTR-2026-0741/);
});
test('elapsed dates never mark a future hearing held or lift a suspension',()=>{
  const before=JSON.stringify(INVESTIGATIONS),c=investigation('china-maritime');
  assert.equal(upcoming(c,'2027-01-11').length,0);assert.equal(c.group,'suspended');
  assert.equal(investigation('structural-excess-capacity').measures[1].state,'scheduled');
  assert.equal(JSON.stringify(INVESTIGATIONS),before);
  assert.match(detailMarkup(c.id),/재개·연장은 별도 확인/);
  const labor=investigation('forced-labor-import-ban');
  assert.equal(labor.updated,'2026-07-28');assert.equal(labor.measures[1].date,'2026-07-24');
});
test('cards search across issues and industries, paginate and escape untrusted query strings',()=>{
  assert.equal((listMarkup().match(/data-ui-case=/g)||[]).length,5);
  assert.equal((listMarkup({filter:'all',query:'반도체'}).match(/data-ui-case=/g)||[]).length,2);
  const first=listMarkup({filter:'all'}),second=listMarkup({filter:'all',page:2});
  assert.equal((first.match(/data-ui-case=/g)||[]).length,6);assert.equal((second.match(/data-ui-case=/g)||[]).length,3);
  const ids=h=>[...h.matchAll(/data-ui-case="([^"]+)"/g)].map(m=>m[1]);assert.equal(new Set([...ids(first),...ids(second)]).size,9);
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
