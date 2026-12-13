import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { renderCountryShell } from '../country-explorer/country-shell.js';

const load = (path) => JSON.parse(readFileSync(new URL(`../../../public/data/${path}`, import.meta.url)));
const personnel = load('personnel/GBR.json');
const region = load('elections_regional_executives_v1.json').countries.GBR;

const openUK = () => {
    const country = { iso3: 'GBR', personnel, regional_executives: region };
    const root = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [] };
    let dialog;
    const shell = renderCountryShell(root, { country, modal: { open: (value) => { dialog = value; } } });
    return { root, shell, get dialog() { return dialog; } };
};

const assertSeatCount = (body, seats) => {
    assert.ok(body.includes(`aria-label="의석 ${seats}석 정당별 분포"`));
    assert.equal((body.match(/<circle /g) || []).length, seats);
};

test('Westminster opens sourced seat diagrams and leadership cards without losing news slots', () => {
    const ui = openUK();
    ui.shell.openSection('house');
    assertSeatCount(ui.dialog.body, 650);
    assert.match(ui.dialog.body, /노동당 404석/);
    assert.match(ui.dialog.body, /data-usa-news-person-name="Lindsay Hoyle"/);
    assert.match(ui.dialog.body, /Dave Doogan/);
    assert.match(ui.dialog.body, /data-usa-politics-related/);
    ui.shell.openSection('senate');
    assertSeatCount(ui.dialog.body, 792);
    assert.match(ui.dialog.body, /크로스벤치 154석/);
    assert.match(ui.dialog.body, /Lord Ponsonby of Shulbrede/);
    assert.match(ui.dialog.body, /The Earl of Kinnoull/);
    assert.doesNotMatch(ui.dialog.body, /실질 과반/);
});

test('Devolved chambers switch by region and distinguish official counts from the Welsh election result', () => {
    const ui = openUK();
    assert.match(ui.root.innerHTML, /data-election-tab="devolved_legislatures"/);
    ui.shell.openSection('devolved_legislatures');
    assertSeatCount(ui.dialog.body, 129);
    assert.match(ui.dialog.body, /영국개혁당 15석/);
    assert.match(ui.dialog.body, /무소속 2석/);
    assert.match(ui.dialog.body, /Kenneth Gibson/);

    ui.dialog.onAction('uk-devolved-chamber', { ukChamber: 'wales' });
    assertSeatCount(ui.dialog.body, 96);
    assert.match(ui.dialog.body, /data-uk-chamber="wales"\s+aria-pressed="true"/);
    assert.match(ui.dialog.body, /2026-05-07 · 총선 결과/);
    assert.match(ui.dialog.body, /Ken Skates/);

    const northernIreland = region.groups[0].regions.find(({ id }) => id === 'northern_ireland');
    ui.shell.openArea({ properties: { name: 'Belfast' } }, [], northernIreland);
    assert.match(ui.dialog.body, /북아일랜드 자치의회 열기/);
    ui.dialog.onAction('uk-devolved-chamber', { ukChamber: 'northern_ireland' });
    assertSeatCount(ui.dialog.body, 90);
    assert.match(ui.dialog.body, /신페인 27석/);
    assert.match(ui.dialog.body, /공동정부 구성 방식/);
    assert.match(ui.dialog.body, /Emma Little-Pengelly/);
    assert.doesNotMatch(ui.dialog.body, /과반 46석/);
});
