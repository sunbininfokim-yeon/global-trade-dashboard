const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../../New for anti/policy.js'),'utf8');
function harness(pathname='/policy/us/ustr',fail=false){
 const calls=[],listeners=new Map();let mounts=0,cleanups=0,navigate;
 const fake={markup:id=>id?`CASE ${id}`:'USTR CASE BOXES',titleFor:()=> '선택 조사',mount:(_root,options)=>{mounts++;navigate=options.navigate;return ()=>cleanups++;}};
 const surface={dataset:{},classList:{add(){},remove(){}},innerHTML:'',querySelector:()=>({}),addEventListener:(t,f)=>listeners.set(t,f),removeEventListener:t=>listeners.delete(t)};
 const window={location:{pathname},history:{pushState(_s,_t,url){window.location.pathname=url;},replaceState(_s,_t,url){window.location.pathname=url;}}};
 const agriculture={markup:id=> id==='states' ? 'STATE AGRICULTURE POLICY PANEL' : 'AGRICULTURE POLICY PANEL',mount:()=>()=>cleanups++};
 vm.runInNewContext(source.replace('  window.USPolicy = {',`investigationsPromise=Promise.resolve(fake);agriculturePromise=Promise.resolve(agriculture);window.testNav={go,pathForLeaf,parseLeafFromPath};window.USPolicy = {`),{window,fake,agriculture,URLSearchParams,clearTimeout,console:{error(){}},fetch:async url=>{calls.push(url);return {ok:!fail,status:fail?503:200,json:async()=>fail?{error:'DB unavailable'}:{congress_overview:{committees:[]},executive_overview:{agencies:[]},policy_areas:[],cfr_titles:[]}};}});
 return {window,surface,calls,listeners,get mounts(){return mounts;},get cleanups(){return cleanups;},get navigate(){return navigate;}};
}
test('direct investigation list and detail load independently from policy DB, with stable nested URLs',async()=>{
 const h=harness();await h.window.USPolicy.render('us-executive',h.surface);
 assert.equal(h.calls.length,0);assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.mounts,1);
 assert.match(h.surface.innerHTML,/class="policy-mode-btn active" data-view="investigations"/);
 assert.match(h.surface.innerHTML,/class="policy-mode-btn" data-view="executive"/);
 assert.equal(h.window.testNav.pathForLeaf('investigations'),'/policy/us/ustr');
 await h.navigate('investigations','structural-excess-capacity');
 assert.match(h.surface.innerHTML,/CASE structural-excess-capacity/);assert.match(h.surface.innerHTML,/행정부/);
 assert.equal(h.window.location.pathname,'/policy/us/ustr/structural-excess-capacity');assert.equal(h.calls.length,0);assert.equal(h.cleanups,1);
 h.window.USPolicy.unmount(h.surface);assert.equal(h.cleanups,2);assert.equal(h.listeners.size,0);
});
test('reload restores a detail route and malformed URL encoding is rejected',async()=>{
 const h=harness('/policy/us/ustr/china-maritime');await h.window.USPolicy.render('us-executive',h.surface);
 assert.match(h.surface.innerHTML,/CASE china-maritime/);assert.equal(h.calls.length,0);
 assert.equal(h.window.testNav.parseLeafFromPath('/policy/us/ustr/%E0%A4'),null);
});
test('USTR is an independent top-level tab; leaving it loads the executive DB lazily',async()=>{
 const h=harness();await h.window.USPolicy.render('us-executive',h.surface);await h.window.testNav.go('executive');
 assert.deepEqual(h.calls,['/api/us/overview']);assert.match(h.surface.innerHTML,/data-view="investigations"/);
 await h.window.testNav.go('investigations');assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.calls.length,1);
});
test('overview outage cannot block a later direct navigation to USTR',async()=>{
 const h=harness('/policy/us/executive',true);await h.window.USPolicy.render('us-executive',h.surface);
 await h.window.testNav.go('investigations');assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.calls.length,1);
});

test('old nested links remain aliases and canonicalize into the independent USTR route',async()=>{
 const h=harness('/policy/us/executive/investigations/china-maritime');
 await h.window.USPolicy.render('us-executive',h.surface);
 assert.equal(h.window.location.pathname,'/policy/us/ustr/china-maritime');assert.equal(h.calls.length,0);
 const list=harness('/policy/us/executive/investigations');await list.window.USPolicy.render('us-executive',list.surface);
 assert.equal(list.window.location.pathname,'/policy/us/ustr');
});

test('agriculture sits after USTR, loads independently, and preserves old rice links', async () => {
 const h = harness('/policy/us/rice-trade/', true);
 await h.window.USPolicy.render('us-policy-hub', h.surface);
 assert.match(h.surface.innerHTML, /data-view="investigations"[^>]*>USTR<\/button>\s*<button[^>]*data-view="agriculture" aria-pressed="true">농산물 정책/);
 assert.match(h.surface.innerHTML, /AGRICULTURE POLICY PANEL/);
 assert.equal(h.window.location.pathname, '/policy/us/agriculture');
 await h.window.testNav.go('investigations');
 assert.match(h.surface.innerHTML, /USTR CASE BOXES/);
 await h.navigate('agriculture');
 assert.match(h.surface.innerHTML, /AGRICULTURE POLICY PANEL/);
 assert.equal(h.cleanups, 2);
 assert.deepEqual(h.calls, []);
});

test('state agriculture links restore the state view and keep the top-level agriculture tab active', async () => {
 const h = harness('/policy/us/agriculture/states', true);
 await h.window.USPolicy.render('us-policy-hub', h.surface);
 assert.match(h.surface.innerHTML, /data-view="agriculture" aria-pressed="true"/);
 assert.match(h.surface.innerHTML, /STATE AGRICULTURE POLICY PANEL/);
 assert.equal(h.window.testNav.parseLeafFromPath('/policy/us/agriculture/missing'), null);
 await h.window.testNav.go('agriculture');
 assert.doesNotMatch(h.surface.innerHTML, /STATE AGRICULTURE POLICY PANEL/);
 assert.equal(h.window.location.pathname, '/policy/us/agriculture');
 await h.window.testNav.go('agriculture', 'states');
 assert.equal(h.window.location.pathname, '/policy/us/agriculture/states');
 assert.deepEqual(h.calls, []);
});
