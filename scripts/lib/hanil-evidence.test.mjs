import test from 'node:test';
import assert from 'node:assert/strict';
import {HANIL_PRODUCTS,HANIL_COMPANIES,HANIL_SOURCES,hanilEvidenceMarkup} from '../../New for anti/policy-simulator/hanil-evidence.mjs';
import {COMPANY_PROFILES,COMPANY_INDUSTRIES,companyADLink,companyCalibration} from '../../New for anti/policy-simulator/company-profiles.mjs';
import {PRODUCTS,policyOptions,initialDraft,elasticityCalibration} from '../../New for anti/policy-simulator/policy-catalog.mjs';
import {AD_CATALOG} from '../../New for anti/policy-simulator/antidumping-catalog.mjs';
import {mountAntidumping} from '../../New for anti/policy-simulator/antidumping-view.mjs';
import {selectCompanyProfile,companyMarkup} from '../../New for anti/policy-simulator/company-view.mjs';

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
  const safeguard=references.find(r=>r.stage==='final_findings_listed');
  assert.equal(safeguard.market,'IND');assert.equal(safeguard.origin,'KOR');
  assert.match(safeguard.kind,/AD 아님/);
  for(const r of references){assert.equal(r.rate_pct,undefined);assert.equal(r.company_id,undefined);}
  const html=hanilEvidenceMarkup('plasticizers');
  assert.match(html,/대상 원산지 한국/);assert.match(html,/신청 기한 경과만으로 재심 개시·완료/);
  assert.match(html,/최종결과 본문의 권고 내용·재무부 부과 고시·현행 적용은 미확인/);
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
      assert.deepEqual(opened,[p.profile,p.id]);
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
