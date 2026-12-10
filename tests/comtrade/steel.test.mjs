// Steel trading desk (2026-12-10): offline contracts for the steel menus,
// their Comtrade baskets and the unit-value / search helpers in steel.js.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import vm from 'node:vm';
import {fileURLToPath} from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const source = (f) => fs.readFileSync(path.join(root, 'New for anti', f), 'utf8');
const KEYS = ['steel', 'steel_hrc', 'steel_crc', 'steel_coated', 'steel_plate', 'steel_long',
    'steel_pipe', 'steel_stainless', 'steel_semi', 'steel_scrap'];

function data(rows = []) {
    const requests = [];
    const window = {document: new Proxy({}, {get: () => () => null}), addEventListener() {}, CountryCoords: () => [10, 10]};
    const fetch = async (url) => {
        if (!String(url).startsWith('/api/comtrade?')) return new Response('{}', {status: 404});
        requests.push(new URL(String(url), 'https://test.invalid'));
        return new Response(JSON.stringify({data: rows}), {headers: {'X-Comtrade-Period': '2025'}});
    };
    vm.runInNewContext(source('data.js'), {window, document: window.document, fetch, URLSearchParams, Response,
        console: {log() {}, warn() {}, error() {}}, setTimeout, clearTimeout});
    return {window, requests};
}

function steel() {
    const window = {};
    vm.runInNewContext(source('steel.js'), {window, console});
    return window.SteelDesk._internal;
}

const row = (reporter, partner, flow, cmd, usd, kg) => ({reporterCode: reporter, partnerCode: partner, flowCode: flow,
    cmdCode: cmd, primaryValue: usd, netWgt: kg, period: '2025'});

test('every steel menu has a screen, a Comtrade basket and a report window', async () => {
    const html = source('index.html');
    const {window} = data();
    await new Promise((r) => setTimeout(r, 0));
    const commodities = JSON.parse(source('scripts/commodity_reports/config/commodities.json')).commodities;
    for (const key of KEYS) {
        assert.match(html, new RegExp(`data-target="${key}"`), key);
        assert.ok(window.TradeData[key], `TradeData.${key}`);
        assert.ok(window.ComtradeHsCodes[key], `hs ${key}`);
        assert.ok(window.TradeData[key].hsNote, `hsNote ${key}`);
        assert.equal(window.TradeData[key].totalVolume, '—', `no invented total for ${key}`);
        assert.ok(commodities[key], `report window ${key}`);
    }
    // The ore menus moved into the steel column, not duplicated.
    for (const ore of ['iron_ore', 'manganese', 'chromium']) {
        assert.equal(html.match(new RegExp(`data-target="${ore}"`, 'g')).length, 1, ore);
    }
    assert.match(html, /<script src="steel\.js\?v=\d+"><\/script>/);
});

test('steel baskets: coils and plate never share an HS line, HS72 is the chapter', async () => {
    const {window} = data();
    await new Promise((r) => setTimeout(r, 0));
    const hs = window.ComtradeHsCodes;
    assert.equal(hs.steel, '72');
    const hrc = hs.steel_hrc.split(','), plate = hs.steel_plate.split(',');
    assert.deepEqual(plate, ['720851', '720852']);
    for (const code of hrc) {
        assert.ok(code.startsWith('7208'), code);
        assert.ok(!plate.includes(code), code);
    }
    assert.equal(hs.steel_stainless, '7219,7220');
    assert.equal(hs.steel_scrap, '7204');
});

test('a multi-line product keeps each line\'s kg, so the desk can price per tonne', async () => {
    const {window, requests} = data([
        row(410, 842, 'X', '7304', 6e6, 4e6),
        row(410, 842, 'X', '7306', 4e6, 4e6),
        row(156, 410, 'X', '7306', 1e6, 2e6),
    ]);
    const arcs = await window.fetchComtradeArcs('steel_pipe');
    assert.equal(requests[0].searchParams.get('hs'), '7304,7305,7306');
    const kr = arcs.find((a) => a.sourceName === 'South Korea' && a.targetName === 'USA');
    assert.deepEqual({...kr.weightByHs}, {7304: 4e6, 7306: 4e6});
    // Basket of three lines: no single netWeightMt on the map (by design)...
    assert.equal(kr.netWeightMt, null);
    // ...but steel tonnes add across a product's own lines.
    const s = steel();
    assert.equal(s.routeTonnes(kr), 8000);
    assert.equal(s.aggregate([kr], 'source')[0].unit, 1250);
});

test('unit value skips routes without weight in both dollars and tonnes', () => {
    const s = steel();
    const arcs = [
        {sourceName: 'Japan', targetName: 'Vietnam', usdValue: 6e6, weightByHs: {7208: 1e7}},
        {sourceName: 'Japan', targetName: 'Thailand', usdValue: 9e6, weightByHs: {}, weightPartial: true},
        {sourceName: 'China', targetName: 'Vietnam', usdValue: 5e6, weightByHs: {7208: 1e7}},
    ];
    const japan = s.aggregate(arcs, 'source').find((r) => r.name === 'Japan');
    assert.equal(japan.usd, 15e6);
    assert.equal(japan.t, 10000);
    assert.equal(japan.unit, 600);
    assert.equal(s.worldUnit(arcs).unit, 550);
});

test('procurement search: cheapest supplier first, markets by best realisation, minimum track record', () => {
    const s = steel();
    const arcs = [
        {sourceName: 'China', targetName: 'South Korea', usdValue: 5e6, weightByHs: {7208: 1e7}},
        {sourceName: 'Japan', targetName: 'South Korea', usdValue: 6e6, weightByHs: {7208: 1e7}},
        {sourceName: 'India', targetName: 'South Korea', usdValue: 1e5, weightByHs: {7208: 2e5}},
        {sourceName: 'South Korea', targetName: 'USA', usdValue: 8e6, weightByHs: {7208: 1e7}},
        {sourceName: 'South Korea', targetName: 'Vietnam', usdValue: 6e6, weightByHs: {7208: 1e7}},
    ];
    const buy = s.rankSuppliers(arcs, 'South Korea', {qty: 20000, minT: 1000});
    assert.deepEqual([...buy.map((r) => r.name)], ['China', 'Japan']);
    assert.equal(buy[0].rank, 1);
    assert.equal(buy[0].estimate, 20000 * 500);
    const sell = s.rankMarkets(arcs, 'South Korea', {minT: 0});
    assert.deepEqual([...sell.map((r) => r.name)], ['USA', 'Vietnam']);
    // Third-country: just another base country.
    assert.deepEqual([...s.rankMarkets(arcs, 'Japan').map((r) => r.name)], ['South Korea']);
});

test('AD card: current deposit is the latest effective final; later preliminaries stay pending', async () => {
    const s = steel();
    const {AD_CATALOG} = await import(path.join(root, 'New for anti/policy-simulator/antidumping-catalog.mjs'));
    for (const ids of Object.values(s.AD_CASES)) {
        for (const id of ids) assert.ok(AD_CATALOG.cases.some((c) => c.case_id === id), id);
    }
    const hrc = AD_CATALOG.cases.find((c) => c.case_id === 'A-580-883');
    const {current, pending} = s.caseStatus(hrc);
    assert.equal(current.stage, 'final');
    assert.ok(current.cash_deposit_effective);
    for (const p of pending) {
        assert.equal(p.stage, 'preliminary');
        assert.ok(p.por_end > current.por_end);
    }
});

test('remedy filter picks trade-remedy headlines in English, Korean and Chinese only', () => {
    const s = steel();
    const t = (original) => ({title: {original}});
    assert.ok(s.isRemedy(t('EU proposes new steel safeguard quota regime')));
    assert.ok(s.isRemedy(t('중국산 후판 반덤핑 관세 최종 판정')));
    assert.ok(s.isRemedy(t('商务部对进口热轧板反倾销调查')));
    assert.ok(!s.isRemedy(t('World crude steel production fell 2% in October')));
});

test('landed cost: CIF build-up, US duties on FOB, others on CIF', () => {
    const s = steel();
    const kr = s.landedCost({fob: 500, freight: 30, insurancePct: 0.2, mfnPct: 0, remedyPct: 10, extraPct: 0, other: 5, destination: 'South Korea'});
    assert.equal(kr.cfr, 530);
    assert.ok(Math.abs(kr.cif - 531.06) < 1e-9);
    assert.ok(Math.abs(kr.remedy - 53.106) < 1e-9);
    assert.ok(Math.abs(kr.landed - (531.06 + 53.106 + 5)) < 1e-9);
    const us = s.landedCost({fob: 500, freight: 30, mfnPct: 0, remedyPct: 10, extraPct: 50, destination: 'USA'});
    assert.equal(s.dutyBasis('USA'), 'FOB');
    assert.equal(us.remedy, 50);
    assert.equal(us.extra, 250);
    assert.equal(us.landed, 530 + 50 + 250);
});

test('FOB prefill: route unit value first, else the origin average', () => {
    const s = steel();
    const arcs = [
        {sourceName: 'Japan', targetName: 'South Korea', usdValue: 7e6, weightByHs: {7209: 1e7}},
        {sourceName: 'Japan', targetName: 'Vietnam', usdValue: 5e6, weightByHs: {7209: 1e7}},
    ];
    assert.deepEqual({...s.suggestedFob(arcs, 'Japan', 'South Korea')}, {value: 700, basis: 'route'});
    assert.deepEqual({...s.suggestedFob(arcs, 'Japan', 'Thailand')}, {value: 600, basis: 'origin'});
    assert.equal(s.suggestedFob(arcs, 'China', 'Thailand'), null);
});

test('US duty flag reads the Federal Register table: in-force cases only, per product', () => {
    const s = steel();
    const doc = {cases: [
        {key: 'steel_hrc', country: 'South Korea', duty: 'AD', in_force: true},
        {key: 'steel_hrc', country: 'South Korea', duty: 'CVD', in_force: true},
        {key: 'steel_hrc', country: 'Japan', duty: 'AD', in_force: false},
        {key: 'steel_pipe', country: 'Japan', duty: 'AD', in_force: true},
    ]};
    assert.equal(s.usDutyOn(doc, 'steel_hrc', 'South Korea'), 'AD/CVD');
    assert.equal(s.usDutyOn(doc, 'steel_hrc', 'Japan'), '');
    assert.equal(s.casesFor(doc, 'steel').length, 3);
    assert.equal(s.casesFor(doc, 'steel_hrc', {inForce: false}).length, 3);
});

test('crude steel series run oldest to newest across releases', () => {
    const s = steel();
    const doc = {releases: [
        {month: '2026-10', countries: [{name: 'China', mt: 70.8}, {name: 'Vietnam', mt: 2.7}]},
        {month: '2026-09', countries: [{name: 'China', mt: 72.0}]},
    ]};
    const series = s.outputSeries(doc);
    assert.deepEqual([...series.China], [72.0, 70.8]);
    assert.deepEqual([...series.Vietnam], [2.7]);
});
