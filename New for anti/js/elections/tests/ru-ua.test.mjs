import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mortar, validFrame, deepFrame, strips, overlapShare, contactSamples, km, selectReports, caseAt, rankedShares } from '../ru-ua/index.js';

const read = kind => JSON.parse(readFileSync(new URL('../../../public/data/ru_ua_' + kind + '_v1.json',import.meta.url)));
const study = read('study');
const { regions, mines, ports, frames, grey } = read('map');

test('housing, damage and cropland use distinct units and missingness', () => {
    assert.equal(Object.keys(regions).length,33);
    for (const key of ['housing','sown','reports','leased','rusLand','damage']) {
        assert.ok(Object.keys(study[key]).every(id => regions[id]));
    }
    assert.equal(Object.keys(study.damage).length,25);
    assert.equal(Object.keys(study.housing).length,24);
    assert.equal(study.housing['UA-14'],91640);
    assert.deepEqual(study.damage['UA-63'],[32.3,73.5]);
    assert.equal(study.damage['RU-BEL'],undefined);
    assert.equal(study.housing['UA-43'],undefined);
    assert.equal(study.sown['RU-ROS'][0],4937.9);
    assert.equal(study.sown['UA-51'][0],1940);
    assert.equal(Object.keys(study.reports).filter(x=>x.startsWith('RU-')).length,6);
});

test('reports and transaction types retain links to identified sources', () => {
    const check = key => assert.equal(new URL(study.sources[key][1]).protocol,'https:');
    for (const row of Object.values(study.reports).flat()) row.slice(3).forEach(check);
    for (const row of [...study.assets,...study.rights]) {
        assert.ok(regions[row[0]] || row[0]==='UA');
        assert.ok(row.length>5);
        row.slice(5).forEach(check);
    }
    assert.match(study.rights.find(r=>r[0]==='UA-35')[3],/승인 전/);
    for (const key of ['hanil','rdna','kse','uaFarm','front','coal','iron_ore']) check(key);
});

test('mine records distinguish output from reserves, latest year from older years', () => {
    assert.equal(new Set(mines.map(m=>m.id)).size,mines.length);
    assert.ok(mines.every(m=>regions[m.region] && ['coal','iron_ore'].includes(m.mineral)));
    const ob = mines.find(m=>m.name==='Obukhovskaya Coal Mine');
    assert.deepEqual(ob.production,[2024,1800000]);
    assert.deepEqual(ob.reserves,[2024,44000000]);
    assert.deepEqual(mines.find(m=>m.name==='Ferrexpo Poltava Mine').production,[2025,763000]);
    assert.equal(mines.find(m=>m.id==='gem-gcmt:M0983').status,'shut_in');
});

test('dated occupation estimates are monthly and reject unrelated or malformed geometries', () => {
    let month = 2024*12+6;
    for (const [date,coordinates] of Object.entries(frames)) {
        const d = new Date(date);
        const current = d.getUTCFullYear()*12+d.getUTCMonth();
        assert.ok(current===month || current===month-1);
        month = current+1;
        const stamp = date.replaceAll('-','');
        const doc = {name:'deepstatemap_data_'+stamp, features:[{geometry:{type:'MultiPolygon',coordinates}}]};
        assert.ok(validFrame(doc,stamp));
        assert.ok(!validFrame(doc,'20000101'));
    }
    assert.ok(month>=2027*12);
    assert.ok(!validFrame({name:'deepstatemap_data_test',features:[{}]},'test'));
    assert.ok(!validFrame({name:'deepstatemap_data_test',features:[{geometry:{type:'MultiPolygon',coordinates:[[[[0,0]]]]}}]},'test'));
});

test('Hanil coverage rounds up whole bags and rejects missing area and invalid allowance', () => {
    assert.deepEqual(mortar(1000,0),[741,800]);
    assert.deepEqual(mortar(1000,10),[815,880]);
    assert.deepEqual(mortar(135,0),[100,108]);
    for (const args of [[0,0],[-1,0],[NaN,0],[100,-1],[10,101],[10,NaN]]) assert.equal(mortar(...args),null);
});

test('only observed unknown-control polygons receive grey, never a synthetic buffer', () => {
    assert.ok(Object.keys(grey).length);
    for (const [date, polygons] of Object.entries(grey)) {
        assert.ok(frames[date]);
        assert.ok(polygons.length>0);
    }
    assert.equal(grey['2026-12-26'].length,32);
    assert.equal(grey['2026-11-30'],undefined);
    const coordinates = [[[33,47],[33,48],[34,48],[33,47]]];
    const feature = kind => ({properties:{name:'status /// geoJSON.status.'+kind+'\n'}, geometry:{type:'Polygon',coordinates}});
    const doc = {id:1798318066,map:{features:[feature('occupied'),feature('dismissed')]}};
    assert.equal(deepFrame(doc),null);
    doc.map.features.push(feature('unknown'));
    assert.deepEqual(deepFrame(doc),['2026-12-26',[coordinates],[coordinates]]);
});

test('ceasefire positions have dated sources for both sides, independent of map time', () => {
    assert.match(study.talks.asOf,/^\d{4}-\d{2}-\d{2}$/);
    assert.deepEqual(study.talks.sides.map(([name])=>name),['러시아','우크라이나']);
    for (const [,positions] of study.talks.sides) {
        for (const row of positions) {
            assert.ok(row.length>=4);
            for (const key of row.slice(3)) assert.ok(study.sources[key][1].startsWith('https://'));
        }
    }
});

test('area comparison clips at region boundaries and counts overlap only once', () => {
    const rect=(x,width)=>[[[x,47],[x+width,47],[x+width,48],[x,48],[x,47]]];
    const region=strips([rect(35,2)]);
    assert.equal(overlapShare(region,strips([])),0);
    assert.equal(overlapShare(region,strips([rect(34,2),rect(35,1)])),50);
    assert.equal(overlapShare(region,strips([rect(35,2)])),100);
});

test('facility identifiers, port metadata, ownership and damage evidence are traceable', () => {
    const linked=key=>assert.equal(new URL(study.sources[key][1]).protocol,'https:');
    assert.equal(ports.filter(p=>p.source==='pw').length,16);
    assert.equal(ports.length,19);
    assert.equal(new Set([...mines,...ports].map(f=>f.id)).size,ports.length+mines.length);
    for (const p of ports) {
        assert.ok(regions[p.region] && p.xy.length===2 && p.xy.every(Number.isFinite));
        assert.ok(Array.isArray(p.cargo));
        linked(p.source);
    }
    assert.ok(km([37.505,47.054],ports.find(p=>p.id==='port707').xy)<1);
    for (const [id,row] of Object.entries(study.mineCases)) {
        assert.ok(mines.some(m=>m.id===id));
        assert.ok(row.length>=4);
        row.slice(3).forEach(linked);
    }
    for (const [id,rows] of Object.entries(study.works)) {
        assert.ok(regions[id]);
        rows.forEach(row=>row.slice(3).forEach(linked));
    }
    for (const [id,[date,,source,rows]] of Object.entries(study.severity)) {
        assert.ok(study.works[id].some(r=>r[0]===date && r.includes(source)));
        assert.ok(rows.every(([,heavy,total])=>heavy>=0 && heavy<=total && total>0));
    }
});

test('contact samples skip coasts and seams shared by adjacent occupied polygons', () => {
    const rect=(x,u)=>[[[x,47],[u,47],[u,48],[x,48],[x,47]]];
    const land=strips([rect(34,37)]);
    assert.deepEqual(contactSamples(land,[rect(34,37)]),[]);
    const line=contactSamples(land,[rect(35,36),rect(36,37)]);
    assert.ok(line.length>50 && line.every(([x])=>x===35));
    assert.ok(Math.abs(km([35,47],[35,48])-111.2)<0.1);
});

test('dated contact distances change the nearby set while retaining surveyed status', () => {
    const land=strips(Object.entries(regions).filter(([k])=>k.startsWith('UA')).flatMap(([,r])=>r.geometry));
    function counts(date) {
        const line=contactSamples(land,frames[date]);
        const near=f=>line.some(pt=>km(pt,f.xy)<=50);
        return [mines.filter(near).length,mines.filter(m=>m.status==='shut_in'&&near(m)).length,ports.filter(near).length];
    }
    assert.deepEqual(counts('2026-12-26'),[35,14,3]);
    assert.deepEqual(counts('2024-12-31'),[43,18,3]);
});

test('damage reports have explicit attribution, scope and engineering evidence', () => {
    const {items,asOf}=read('news');
    assert.ok(new Set(items.map(r=>r.region)).size>=13);
    const unique=new Set();
    for (const row of items) {
        assert.ok(regions[row.region]);
        assert.match(row.date,/^\d{4}-\d{2}-\d{2}$/);
        assert.ok(row.date<=asOf);
        assert.ok(row.actor && row.weapon && row.kind && row.title && row.body && row.damage && row.work);
        assert.ok(row.urls.length && row.urls.every(url=>new URL(url).protocol==='https:'));
        assert.ok(row.xy===null || (row.xy.length===2 && row.xy.every(Number.isFinite)));
        assert.ok(row.work==='진단 미확인'||row.when==='복구 보도일');
        unique.add([row.date,row.place,row.title].join('/'));
    }
    assert.equal(unique.size,items.length);
    assert.ok(items.some(r=>r.work==='전면 재건축'&&r.urls.length>1));
    assert.ok(items.some(r=>r.work==='구조 보강'));
});

test('news scope respects week, province, missing location, map radius and repair filter', () => {
    const {items,asOf:through}=read('news');
    const reports=opts=>selectReports(items.filter(r=>r.date<="2026-12-27"),{through:"2026-12-27",...opts},r=>r.place==='벨고로드'?50:200);
    assert.ok(reports({region:'UA-14'}).every(r=>r.region==='UA-14'));
    assert.ok(reports({limit:Infinity}).every(r=>r.xy));
    assert.ok(reports({kind:'광산'}).some(r=>r.xy===null));
    assert.equal(reports({limit:50,work:'기록'})[0].work,'구조 보강');
    assert.equal(reports({limit:49}).length,0);
    assert.ok(reports({weapon:'포격'}).some(r=>r.kind==='교육'));
    assert.equal(reports({through:'2024-12-31',from:'2024-01-01'})[0].work,'전면 재건축');
    const week=reports({through:'2026-12-27',from:'2026-12-21',region:'UA-14'});
    assert.deepEqual(week.map(r=>r.caseId).sort(),[
        'UA-14-2026-12-22-12','UA-14-2026-12-23-08','UA-14-2026-12-26-27',
        'UA-14-2026-12-26-28','UA-14-2026-12-26-29','UA-14-2026-12-27-36',
        'UA-14-2026-12-27-37','UA-14-2026-12-27-38','UA-14-2026-12-27-39'
    ]);
});

test('area range ranks individual maps and distinguishes them from spatial consensus', () => {
    const d=read('compare');
    assert.equal(d.places,33141);
    assert.deepEqual(d.sources,['DeepState','UAControlMap','Wikipedia']);
    assert.equal(d.levels.length,3);
    assert.ok(d.levels.every(polys=>polys.length>0));
    assert.equal(Object.keys(d.stats).length,1+Object.keys(regions).filter(k=>k.startsWith('UA')).length);
    for (const [code,{agreement:[common,majority,any],coverage}] of Object.entries(d.stats)) {
        const [[lo],[mid],[hi]]=rankedShares(d,code);
        assert.ok(common<=lo && lo<=mid && mid<=hi && hi<=any);
        assert.ok(common<=majority && majority<=any && any<=100);
        assert.ok(coverage>85 && coverage<101);
    }
    if (d.day==='2026-12-23') {
        assert.deepEqual(rankedShares(d,'UA-14').map(([v])=>v),[79.939,81.393,82.111]);
        assert.deepEqual(d.stats['UA-14'].agreement,[78.543,81.598,83.302]);
    }
});

test('case IDs persist, dated updates carry evidence and do not duplicate damage',()=>{
    const {items,asOf}=read('news');
    assert.equal(new Set(items.map(r=>r.caseId)).size,items.length);
    for (const r of items) {
        assert.match(r.caseId,/^[a-zA-Z0-9_-]+$/);
        const seen=new Set();
        let date=r.date;
        for (const u of r.updates) {
            assert.match(u.date,/^\d{4}-\d{2}-\d{2}$/);
            assert.ok(u.date>=date && u.date<=asOf);
            assert.ok(u.stage && u.credit && u.body && u.work);
            assert.ok(u.urls.length && u.urls.every(url=>new URL(url).protocol==='https:'));
            assert.ok(!seen.has(u.date+u.urls[0]));
            seen.add(u.date+u.urls[0]);
            date=u.date;
        }
    }
    const row=items.find(r=>r.place==='드니프로'&&r.date==='2026-09-03');
    assert.equal(caseAt(row,'2026-09-05').updates.length,0);
    const rows=selectReports([row],{through:'2026-09-30',from:'2026-09-28'},()=>0);
    assert.equal(rows.length,1);
    assert.equal(rows[0].updates.at(-1).stage,'철거 착수');
    assert.equal(row.date,'2026-09-03');
});
