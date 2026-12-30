import test from 'node:test';
import assert from 'node:assert/strict';
import {HANIL_PRODUCTS,HANIL_COMPANIES,HANIL_SOURCES,hanilEvidenceMarkup,newHanilTradeContext,updateHanilTradeContext,hanilDestination,assertHanilUSCalculation} from '../../New for anti/policy-simulator/hanil-evidence.mjs';
import {COMPANY_PROFILES,COMPANY_INDUSTRIES,companyADLink,companyCalibration} from '../../New for anti/policy-simulator/company-profiles.mjs';
import {PRODUCTS,policyOptions,initialDraft,elasticityCalibration} from '../../New for anti/policy-simulator/policy-catalog.mjs';
import {simulateCompany} from '../../New for anti/policy-simulator/company-model.mjs';
import {AD_CATALOG} from '../../New for anti/policy-simulator/antidumping-catalog.mjs';
import {mountAntidumping} from '../../New for anti/policy-simulator/antidumping-view.mjs';
import {selectCompanyProfile,companyMarkup,mountCompany} from '../../New for anti/policy-simulator/company-view.mjs';

test('Hanil manufacturer and trader remain distinct from product origins and curated SAP duties',()=>{
  const before=JSON.stringify(AD_CATALOG);
  assert.equal(HANIL_COMPANIES.length,2);
  assert.equal(COMPANY_PROFILES['hanil-cement'].business_role,'manufacturer');
  assert.equal(COMPANY_PROFILES['hanil-international'].business_role,'trader');
  for(const firm of HANIL_COMPANIES){
    const p=COMPANY_PROFILES[firm.id];
    for(const field of ['financial','ad','product_origin','product_price','product_quantity','product_variable_cost','product_fixed_cost'])assert.equal(p[field],null);
  }
  for(const p of HANIL_PRODUCTS){
    const group=COMPANY_INDUSTRIES.find(g=>g.id===(p.industry_id || p.id));
    assert.equal(group.case_id,null);assert.deepEqual(group.profiles,[p.profile]);
    assert.equal(companyADLink(p.profile,p.id),null);
    assert.equal(companyCalibration(p.profile,p.id).selected_product_source.url,p.source.url);
    assert.equal(companyCalibration(p.profile,p.id).selected_product_source.status,p.source.status);
    assert.equal(PRODUCTS[p.id].hts,'');assert.equal(PRODUCTS[p.id].elasticity,undefined);
    for(const origin of ['KOR','CHN','JPN','VNM','MEX'])assert.deepEqual(policyOptions(p.id,origin),[]);
    assert.equal(elasticityCalibration(initialDraft(p.id)).sigma.kind,'user_assumption');
  }
  assert.equal(companyADLink('ad-lg-chem','sap').case_id,'A-580-914');
  assert.ok(!COMPANY_INDUSTRIES.find(g=>g.case_id==='A-580-914').profiles.includes('hanil-international'));
  assert.equal(JSON.stringify(AD_CATALOG),before);
});

test('verified quarterly filing replaces the mirror while product identities and current duties remain unresolved',()=>{
  assert.equal(HANIL_SOURCES.quarterlyMirror.status,'secondary_only');
  assert.equal(HANIL_SOURCES.annual.status,'primary_text_checked');
  assert.equal(HANIL_SOURCES.quarterly.status,'primary_text_checked');
  assert.equal(HANIL_SOURCES.quarterly.http_status,200);
  assert.match(HANIL_SOURCES.quarterly.sha256,/^[a-f0-9]{64}$/);
  for(const id of ['sap','plasticizers','coal']){
    const product=HANIL_PRODUCTS.find(p=>p.id===id);
    assert.equal(product.source,HANIL_SOURCES.quarterly);
    assert.equal(companyCalibration(product.profile,id).selected_product_source.status,'primary_text_checked');
  }
  const plastics=hanilEvidenceMarkup('plasticizers');
  assert.match(plastics,/무역 취급 · 공식 자료 확인/);
  assert.ok(!plastics.includes('financialfilings.com'));
  assert.ok(!plastics.includes('공식 원문 대조는 확인 예정'));
  assert.match(plastics,/DOTP·DINP·DEHP·DEHCH/);assert.match(plastics,/세부 물질은 미확인/);
  assert.match(plastics,/A-580-889/);assert.match(plastics,/현행 세율 확인 예정/);
  assert.match(hanilEvidenceMarkup('coal'),/러시아산 석탄 등의 미국 수입 금지/);
  assert.match(hanilEvidenceMarkup('cement'),/EU/);assert.match(hanilEvidenceMarkup('cement'),/AD 아님/);
  assert.equal(hanilEvidenceMarkup('switchgear'),'');
  assert.ok(HANIL_PRODUCTS.every(p=>!('rate_pct' in p)&&!('margin_pct' in p)&&!('market_share' in p)));
});

test('DOTP review opportunity and Indian safeguard listing are scoped reference records, never Hanil AD stages or rates',()=>{
  const references=HANIL_PRODUCTS.find(p=>p.id==='plasticizers').references;
  const review=references.find(r=>r.stage==='review_opportunity');
  assert.equal(review.market,'USA');assert.equal(review.origin,'KOR');
  assert.equal(review.case_id,'A-580-889');assert.equal(review.por_start,'2025-08-01');assert.equal(review.por_end,'2026-07-31');
  assert.equal(review.source.published,'2026-08-04');
  const safeguard=references.find(r=>r.stage==='final_recommendation_verified');
  assert.equal(safeguard.market,'IND');assert.equal(safeguard.origin,'KOR');
  assert.match(safeguard.kind,/AD 아님/);
  for(const r of references){assert.equal(r.rate_pct,undefined);assert.equal(r.company_id,undefined);}
  const html=hanilEvidenceMarkup('plasticizers');
  assert.match(html,/대상 원산지 한국/);assert.match(html,/신청 기한 경과만으로 재심 개시·완료/);
  assert.match(html,/40\/2026-Customs/);
  assert.match(html,/2026-12-18 ~ 2027-12-17 · 7.50%/);
  assert.match(html,/2027-12-18 ~ 2028-12-17 · 5.625%/);
  assert.ok(!html.includes('실제 부과 미확인'));
  assert.match(html,/대상 거래기간 2025-08-01 ~ 2026-07-31/);
  assert.match(hanilEvidenceMarkup('coal'),/대상 원산지 러시아/);
});

test('AD industry → Hanil trader → company inputs works across origins without an unrelated SAP calculator',()=>{
  const nodes=new Map(),handlers={};
  const root={contains:()=>true,querySelector(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',focus(){},classList:{add(){}}});return nodes.get(s);},querySelectorAll:()=>[],addEventListener(t,f){(handlers[t]??=[]).push(f);}};
  let opened;const clean=mountAntidumping(root,{openCompany:(...args)=>opened=args});
  const send=(type,attr,value,dataset={})=>{const el={value,dataset,hasAttribute:k=>k===attr,closest(){return this;}};handlers[type].forEach(f=>f({target:el}));};
  for(const p of HANIL_PRODUCTS){
    send('click','data-ad-industry',null,{adIndustry:p.industry_id || p.id});
    for(const origin of ['KOR','CHN']){
      send('input','data-ad-origin-country',origin);
      send('click','data-ad-profile',null,{adProfile:p.profile});
      send('click','data-ad-open-company',null);
      assert.deepEqual(opened,[p.profile,p.id,newHanilTradeContext()]);
      assert.match(nodes.get('[data-ad-notice-review]').innerHTML,/data-hanil-evidence/);
      assert.ok(!nodes.get('[data-ad-editor]').innerHTML.includes('data-ad-form'));
      assert.ok(!nodes.get('[data-ad-process]').innerHTML.includes('data-ad-stage'));
    }
    selectCompanyProfile(p.profile,p.id);
    const html=companyMarkup();assert.match(html,/data-hanil-evidence/);
    assert.match(html,/제품 원산지 선택/);assert.match(html,/실제 미국향 거래·원가/);
    if(p.id==='plasticizers'){
      assert.match(html,/dart.fss.or.kr\/report\/viewer.do/);
      assert.ok(!html.includes('가소제 취급은 공시 전재의 공식 원문 확인 예정'));
    }
  }
  clean();
});

test('trade direction filters by actual import market without turning missing material into an exemption',()=>{
  const initial=newHanilTradeContext(),kr=updateHanilTradeContext(initial,'route','korea_import');
  const us=updateHanilTradeContext(initial,'route','us_export');
  const third=updateHanilTradeContext(initial,'route','third_country');
  const india=updateHanilTradeContext(third,'market','IND');
  assert.deepEqual(initial,{route:'unspecified',market:''});assert.equal(hanilDestination(kr),'KOR');assert.equal(hanilDestination(us),'USA');
  assert.equal(hanilDestination(third),null);assert.equal(hanilDestination(india),'IND');
  assert.throws(()=>updateHanilTradeContext(initial,'market','IND'));
  assert.throws(()=>updateHanilTradeContext(initial,'route','unknown'));
  assert.throws(()=>updateHanilTradeContext(third,'market','unknown'));
  assert.equal(updateHanilTradeContext(india,'route','us_export').market,'');
  const kh=hanilEvidenceMarkup('plasticizers',kr),uh=hanilEvidenceMarkup('plasticizers',us),ih=hanilEvidenceMarkup('plasticizers',india);
  assert.match(kh,/규제 자료 미수록 · 규제 없음이나 0%를 뜻하지 않습니다/);
  assert.ok(!kh.includes('govinfo.gov'));assert.ok(!kh.includes('dgtr.gov.in'));
  assert.match(uh,/2025-01750/);assert.match(uh,/AD 명령 철회 아님/);assert.ok(!uh.includes('dgtr.gov.in'));
  assert.match(ih,/dgtr.gov.in/);assert.ok(!ih.includes('govinfo.gov'));
  assert.match(ih,/추가 관세율 100%·75%를 뜻하지 않습니다/);
  assert.ok(!hanilEvidenceMarkup('plasticizers',third).includes('data-hanil-related-reference'));
  assert.throws(()=>assertHanilUSCalculation('hanil-international','sap',kr),/미국 수입/);
  assert.doesNotThrow(()=>assertHanilUSCalculation('hanil-international','sap',us));
  assert.doesNotThrow(()=>assertHanilUSCalculation('ad-lg-chem','sap',initial));
  assert.throws(()=>assertHanilUSCalculation('ad-lg-chem','sap',kr));
});

test('company model cannot calculate a non-US transaction disguised as a US tariff scenario',()=>{
  const input={company:'한일 거래',product:'plasticizers',origin:'KOR',policy_confirmed:true,period:'사용자 가정',price:100,quantity:100,cost:70,fixed_cost:0,cost_change_pct:0,tariff_before:5,tariff_after:10,absorption_pct:50,price_elasticity:2,locked_share_pct:0,competitor_change_pct:0,market_change_pct:0,capacity:'',competitor_price:'',response_mode:'manual'};
  for(const context of [{route:'korea_import',market:''},{route:'third_country',market:'IND'},{route:'third_country',market:''}]){
    assert.throws(()=>simulateCompany({...input,calibration:{trade_evidence_context:context}}),/미국 수입 거래/);
  }
  const context={route:'third_country',market:'USA'};
  const r=simulateCompany({...input,calibration:{trade_evidence_context:context}});
  assert.deepEqual(r.inputs.calibration.trade_evidence_context,context);
  assert.ok(Number.isFinite(r.profit_after));
});

test('mounted trade selectors preserve direction across origin changes, reset on product change and discard old company output',()=>{
  const harness=()=>{const nodes=new Map(),handlers={};const root={contains:()=>true,querySelector(s){if(!nodes.has(s))nodes.set(s,{innerHTML:'',focus(){},classList:{add(){}}});return nodes.get(s);},querySelectorAll:()=>[],addEventListener(t,f){(handlers[t]??=[]).push(f);}};return {nodes,root,send(type,attr,value,dataset={}){const el={value,dataset,hasAttribute:k=>k===attr,closest(){return this;}};handlers[type].forEach(f=>f({target:el}));}};};
  const ad=harness();let opened;const disposeAD=mountAntidumping(ad.root,{openCompany:(...args)=>opened=args});
  ad.send('click','data-ad-industry',null,{adIndustry:'plasticizers'});
  ad.send('input','data-hanil-route','third_country');ad.send('input','data-hanil-market','IND');
  ad.send('input','data-ad-origin-country','CHN');
  assert.match(ad.nodes.get('[data-ad-notice-review]').innerHTML,/value="IND" selected/);
  assert.ok(!ad.nodes.get('[data-ad-notice-review]').innerHTML.includes('govinfo.gov'));
  ad.send('click','data-ad-profile',null,{adProfile:'hanil-international'});ad.send('click','data-ad-open-company',null);
  assert.deepEqual(opened,['hanil-international','plasticizers',{route:'third_country',market:'IND'}]);
  selectCompanyProfile(...opened);
  const c=harness(),disposeCompany=mountCompany(c.root,{getCountryResult:()=>null});
  assert.match(companyMarkup(),/value="IND" selected/);
  c.nodes.set('[data-company-results]',{innerHTML:'obsolete calculated output'});
  c.send('input','data-hanil-route','korea_import');
  assert.ok(!c.nodes.get('[data-company-results]').innerHTML.includes('obsolete calculated output'));
  assert.match(c.nodes.get('[data-company-editor]').innerHTML,/규제 자료 미수록/);
  c.send('input','unused','CHN',{companyKey:'origin'});
  assert.match(c.nodes.get('[data-company-editor]').innerHTML,/value="korea_import" selected/);
  c.send('input','unused','coal',{companyKey:'product'});
  assert.match(c.nodes.get('[data-company-editor]').innerHTML,/value="unspecified" selected/);
  disposeCompany();disposeAD();
});
