import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  INDIA_SAFEGUARD, plasticizerDuty, propyleneImpact, coalScreen, coalQuote,
} from '../../New for anti/policy-simulator/materials-model.mjs';
import { materialsMarkup } from '../../New for anti/policy-simulator/materials-view.mjs';
import { hanilEvidenceMarkup, hanilDestination, newHanilTradeContext, updateHanilTradeContext } from '../../New for anti/policy-simulator/hanil-evidence.mjs';
import { lookupAD } from '../../New for anti/policy-simulator/antidumping-model.mjs';
import { reviewProgress } from '../../New for anti/policy-simulator/antidumping-guide.mjs';
import { markup } from '../../New for anti/policy-simulator/view.mjs';

const koreaIndia = { origin:'KOR', market:'IND', product:'DOTP', code:'29173920',
  entry:'2026-12-18', value:'1000000', confirmed:true };

test('233A and 233B use one inclusive window per entry with the gazetted decimal precision', () => {
  for (const [date,row,expected] of [
    ['2026-12-18','233A',75000], ['2027-12-17','233A',75000],
    ['2027-12-18','233B',56250], ['2028-12-17','233B',56250],
  ]) {
    const r = plasticizerDuty({...koreaIndia,entry:date});
    assert.equal(r.current.row,row);
    assert.equal(r.current.amount,expected);
    assert.equal(r.duties[0].amount - r.duties[1].amount,18750);
  }
  assert.equal(plasticizerDuty({...koreaIndia,value:'0.20'}).current.amount,0.02);
  for (const entry of ['2026-12-17','2028-12-18','2027-02-29','2027-2-1','']) {
    assert.throws(()=>plasticizerDuty({...koreaIndia,entry}));
  }
});

test('India requires a named material, a listed Indian tariff item and verified Korean CEPA scope', () => {
  assert.deepEqual(INDIA_SAFEGUARD.codes,['29171390','29172000','29173200','29173300','29173920','29173930','29173950','29173990']);
  assert.equal(plasticizerDuty({...koreaIndia,product:'DEHCH'}).current.pct,'7.50');
  for (const changed of [{product:'DINP'},{product:'other'},{origin:'CHN'},{market:'USA'},{code:'291739'},{code:'29173923'},
    {confirmed:false},{confirmed:'true'},{value:''},{value:'0'},{value:'-1'},{value:'1.001'},{value:'1e7'}]) {
    assert.throws(()=>plasticizerDuty({...koreaIndia,...changed}));
  }
  const india = updateHanilTradeContext(newHanilTradeContext(),'route','india_export');
  assert.equal(hanilDestination(india),'IND');
  assert.match(hanilEvidenceMarkup('plasticizers',india),/data-material-open="plasticizers"/);
  assert.doesNotMatch(hanilEvidenceMarkup('plasticizers',{route:'us_export'}),/data-material-open="plasticizers"|40\/2026-Customs/);
});

test('LG Chem preliminary zero has no deposit instruction or automatic trader carryover', () => {
  const p=reviewProgress('A-580-914','sap-2024-25','lg-chem');
  assert.equal(p.latest_stage,'preliminary');
  assert.equal(p.stages.find(x=>x.id==='final').state,'unknown');
  const entry = { case_id:'A-580-914', company_id:'lg-chem', entry_date:'2026-10-11' };
  assert.equal(lookupAD(entry).document.document_id,'2026-19625');
  assert.equal(lookupAD({...entry,company_id:'hanil-international'}).rate_pct,null);
  const html=materialsMarkup('sap');
  assert.match(html,/2026-12-18 · 예비/);
  assert.match(html,/2026-09-25 · 직전 최종/);
  assert.match(html,/2026-25837/);
  assert.doesNotMatch(html,/undefined|NaN/);
});

test('propylene compares both prices and user-assumed rates with the same conversion input', () => {
  const example = {base:900,scenario:950,baseRate:0,scenarioRate:5,usage:0.6,volume:1000};
  const result = propyleneImpact(example);
  assert.equal(result.oldCost,540);
  assert.equal(result.newCost,598.5);
  assert.equal(result.totalChange,58500);
  assert.equal(propyleneImpact({...example,scenario:800,scenarioRate:0}).totalChange,-60000);
  for (const changed of [{volume:0},{usage:''},{usage:-1},{baseRate:''},{scenarioRate:Infinity}]) {
    assert.throws(()=>propyleneImpact({...example,...changed}));
  }
});

const quote = {grade:'bituminous',market:'KOR',origin:'AUS',exportedFrom:'AUS',fob:90,freight:20,fees:10,heat:6000};
test('coal uses as-received energy and keeps per-tonne and per-Gcal rankings distinct', () => {
  for (const grade of ['bituminous','anthracite']) {
    const a = coalQuote({...quote,grade});
    const b = coalQuote({...quote,grade,fob:80,freight:13,fees:7,heat:4500});
    assert.equal(a.delivered,120);
    assert.equal(a.costPerGcal,20);
    assert.ok(b.delivered < a.delivered && b.costPerGcal > a.costPerGcal);
  }
  for (const changed of [{heat:0},{heat:''},{freight:''},{fees:-1},{origin:''},{grade:'coke'},{market:''}]) {
    assert.throws(()=>coalQuote({...quote,...changed}));
  }
});

test('only Korean bituminous imports can opt into basic excise with an explicit exchange rate', () => {
  assert.equal(coalQuote(quote).excise,0);
  const taxed={...quote,koreanExcise:true,krwPerUsd:1150};
  const result=coalQuote(taxed);
  assert.equal(result.excise,40);
  assert.equal(result.delivered,160);
  for (const change of [{grade:'anthracite'},{market:'USA'},{krwPerUsd:''},{krwPerUsd:0}]) {
    assert.throws(()=>coalQuote({...taxed,...change}));
  }
});

test('coal origin and export restrictions suspend the comparison independently of the price', () => {
  for (const [market,origin,exportedFrom,source] of [
    ['USA','RUS','CHN','us'], ['EU','RUS','AUS','eu'], ['EU','AUS','RUS','eu'],
    ['KOR','PRK','CHN','un'], ['KOR','AUS','PRK','un'],
  ]) {
    const q = coalQuote({grade:'anthracite',market,origin,exportedFrom});
    assert.equal(q.hold,true);
    assert.equal(q.source,source);
    assert.equal(q.delivered,undefined);
  }
  assert.equal(coalScreen({...quote,origin:'RUS'}).hold,false);
});

test('all five panels are discoverable and use independent inputs with source links', () => {
  assert.match(markup(),/data-simulator-tab="materials"/);
  for (const item of ['plasticizers','sap','propylene','bituminous','anthracite']) {
    const html=materialsMarkup(item);
    assert.ok(html.includes(`data-material-form="${item}"`));
    assert.match(html,/href="https:/);
    assert.doesNotMatch(html,/undefined|NaN|data-company-tariff|data-ad-form/);
  }
  assert.match(materialsMarkup('anthracite'),/2701\.11/);
  assert.match(materialsMarkup('bituminous'),/2701\.12/);
  assert.throws(()=>materialsMarkup('constructor'));
});
