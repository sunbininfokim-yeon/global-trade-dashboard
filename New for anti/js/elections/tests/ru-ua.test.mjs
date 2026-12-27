import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { mortar, validFrame, deepFrame, strips, overlapShare, contactSamples, km } from '../ru-ua/index.js';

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
