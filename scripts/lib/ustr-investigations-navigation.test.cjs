const {test}=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const source=fs.readFileSync(require.resolve('../../New for anti/policy.js'),'utf8');
function harness(pathname='/policy/us/executive/investigations',fail=false){
 const calls=[],listeners=new Map();let mounts=0,cleanups=0,navigate;
 const fake={markup:id=>id?`CASE ${id}`:'USTR CASE BOXES',titleFor:()=> '선택 조사',mount:(_root,options)=>{mounts++;navigate=options.navigate;return ()=>cleanups++;}};
 const surface={dataset:{},classList:{add(){},remove(){}},innerHTML:'',querySelector:()=>({}),addEventListener:(t,f)=>listeners.set(t,f),removeEventListener:t=>listeners.delete(t)};
 const window={location:{pathname},history:{pushState(_s,_t,url){window.location.pathname=url;},replaceState(_s,_t,url){window.location.pathname=url;}}};
 vm.runInNewContext(source.replace('  window.USPolicy = {',`investigationsPromise=Promise.resolve(fake);window.testNav={go,pathForLeaf,parseLeafFromPath};window.USPolicy = {`),{window,fake,URLSearchParams,clearTimeout,console:{error(){}},fetch:async url=>{calls.push(url);return {ok:!fail,status:fail?503:200,json:async()=>fail?{error:'DB unavailable'}:{congress_overview:{committees:[]},executive_overview:{agencies:[]},policy_areas:[],cfr_titles:[]}};}});
 return {window,surface,calls,listeners,get mounts(){return mounts;},get cleanups(){return cleanups;},get navigate(){return navigate;}};
}
test('direct investigation list and detail load independently from policy DB, with stable nested URLs',async()=>{
 const h=harness();await h.window.USPolicy.render('us-executive',h.surface);
 assert.equal(h.calls.length,0);assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.mounts,1);
 assert.equal(h.window.testNav.pathForLeaf('investigations'),'/policy/us/executive/investigations');
 await h.navigate('investigations','structural-excess-capacity');
 assert.match(h.surface.innerHTML,/CASE structural-excess-capacity/);assert.match(h.surface.innerHTML,/행정부/);
 assert.equal(h.window.location.pathname,'/policy/us/executive/investigations/structural-excess-capacity');assert.equal(h.calls.length,0);assert.equal(h.cleanups,1);
 h.window.USPolicy.unmount(h.surface);assert.equal(h.cleanups,2);assert.equal(h.listeners.size,0);
});
test('reload restores a detail route and malformed URL encoding is rejected',async()=>{
 const h=harness('/policy/us/executive/investigations/china-maritime');await h.window.USPolicy.render('us-executive',h.surface);
 assert.match(h.surface.innerHTML,/CASE china-maritime/);assert.equal(h.calls.length,0);
 assert.equal(h.window.testNav.parseLeafFromPath('/policy/us/executive/investigations/%E0%A4'),null);
});
test('executive hub links to the box list; leaving static module loads DB lazily',async()=>{
 const h=harness();await h.window.USPolicy.render('us-executive',h.surface);await h.window.testNav.go('executive');
 assert.deepEqual(h.calls,['/api/us/overview']);assert.match(h.surface.innerHTML,/data-view="investigations"/);
 await h.window.testNav.go('investigations');assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.calls.length,1);
});
test('overview outage cannot block a later direct navigation to USTR',async()=>{
 const h=harness('/policy/us/executive',true);await h.window.USPolicy.render('us-executive',h.surface);
 await h.window.testNav.go('investigations');assert.match(h.surface.innerHTML,/USTR CASE BOXES/);assert.equal(h.calls.length,1);
});
