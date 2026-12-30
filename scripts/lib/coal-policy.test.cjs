'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const app = path.resolve(__dirname, '../../New for anti');
const doc = JSON.parse(fs.readFileSync(path.join(app, 'public/data/coal_policy_v1.json'), 'utf8'));
const window = {};
for (const file of ['card-format.js', 'coal-policy.js']) vm.runInNewContext(fs.readFileSync(path.join(app, file), 'utf8'), { window });
const { cardHtml } = window.CoalPolicy;

test('every row has a known status, a headline and a sourced link', () => {
    assert.equal(new Set(doc.countries.map((c) => c.iso3)).size, doc.countries.length);
    for (const c of doc.countries) {
        assert.match(c.iso3, /^[A-Z]{3}$/);
        assert.ok(doc.labels[c.status] && c.headline_ko && c.points.length, c.iso3);
        assert.ok(c.sources.length && c.sources.every((s) => /^https:\/\//.test(s.url) && s.label && ['official', 'official_unread', 'reported'].includes(s.basis)), c.iso3);
        assert.ok(!/undefined|null|\[object/.test(cardHtml(doc, c.iso3)), c.iso3);
    }
});

test('Korea shows its three stages and they add up to 60', () => {
    const kor = doc.countries.find((c) => c.iso3 === 'KOR');
    assert.equal(kor.phases.reduce((n, p) => n + p.units, 0), 60);
    assert.match(cardHtml(doc, 'KOR'), /2040 · 정부 발표[\s\S]*2027~2032[\s\S]*23기/);
});

test('the world view lists all; an unresearched country draws nothing', () => {
    const world = cardHtml(doc, null);
    for (const c of doc.countries) assert.ok(world.includes(c.country_ko));
    assert.match(world, /유럽·튀르키예 \d+개국/);
    assert.ok(world.indexOf('그리스') < world.indexOf('폴란드'), 'earliest exit first');
    assert.equal(cardHtml(doc, 'BRA'), '');
});

test('the large producers and burners are covered, and only confirmed originals read as official', () => {
    const byIso = Object.fromEntries(doc.countries.map((c) => [c.iso3, c]));
    for (const iso of ['USA', 'CAN', 'ZAF', 'VNM', 'PHL', 'RUS']) {
        assert.ok(byIso[iso], iso);
        assert.ok(byIso[iso].sources.every((s) => s.basis !== 'official'), iso);
    }
    assert.match(cardHtml(doc, 'PHL'), /신규 금지/);
});

test('key figures come from the researched text; amounts are bold, years are not', () => {
    for (const c of doc.countries) for (const x of c.figures) {
        assert.ok([c.headline_ko, ...c.points.map((q) => q.text_ko)].join(' ').includes(x.value_ko), `${c.iso3} ${x.value_ko}`);
    }
    const bold = (text) => [...window.CardFormat.strong(text).matchAll(/<b[^>]*>(.*?)<\/b>/g)].map((m) => m[1]);
    assert.deepEqual(bold('2030년까지 32.3GW, 660MW, 6억 6,200만 톤, 42~44%, 60기를 폐지. 5호기는 2027년'), ['32.3GW', '660MW', '6억 6,200만 톤', '42~44%', '60기']);
});

test('details stay folded until asked for', () => {
    const shown = cardHtml(doc, 'VNM').replace(/<details[\s\S]*<\/details>/, '');
    assert.match(shown, /32\.3GW/);
    assert.match(shown, /원문 확인 전/);
    assert.ok(!shown.includes('심사위원회') && !shown.includes('Vietstock'));
});
