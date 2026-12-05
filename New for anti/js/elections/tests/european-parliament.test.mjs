import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { parliamentHtml, openEuropeanParliament } from '../briefs/european-parliament.js';

const data = JSON.parse(readFileSync(new URL('../../../public/data/european_parliament_v1.json', import.meta.url)));
const sum = (seats) => seats.reduce((total, count) => total + count, 0);

test('both European Parliament snapshots reconcile to the official group and member-state totals', () => {
    const { groups, member_states: states } = data;
    assert.equal(new Set(states.map(({ code }) => code)).size, 27);
    assert.deepEqual(groups.map(({ code }) => code), ['EPP', 'S&D', 'PfE', 'ECR', 'Renew', 'Greens/EFA', 'The Left', 'ESN', 'NI']);
    assert.equal(sum(states.map(({ seats }) => seats)), 720);
    for (const country of states) {
        for (const date of ['opening', 'current']) {
            const seats = country[date];
            assert.equal(seats.length, groups.length, country.code);
            assert.ok(seats.every((n) => Number.isInteger(n) && n >= 0), country.code);
            assert.equal(sum(seats), country.seats, country.code);
        }
    }
    const totals = (key) => groups.map((_, i) => sum(states.map((country) => country[key][i])));
    assert.deepEqual(totals('opening'), [188, 136, 84, 78, 77, 53, 46, 25, 33]);
    assert.deepEqual(totals('current'), [185, 135, 86, 84, 78, 53, 45, 27, 27]);
});

test('European Parliament renders seat changes, all delegations and official officer profiles', () => {
    const { president, vice_presidents, quaestors } = data.officers;
    assert.equal(new Set([president, ...vice_presidents, ...quaestors].map(({ id }) => id)).size, 20);
    assert.equal(vice_presidents.length, 14);
    assert.equal(quaestors.length, 5);
    const html = parliamentHtml(data);
    assert.match(html, /재적 과반<\/dt><dd>361석/);
    assert.match(html, /50\.74%/);
    assert.match(html, /<td>78<\/td><td><strong>84<\/strong><\/td><td>\+6<\/td>/);
    assert.match(html, /Roberta Metsola/);
    assert.match(html, /\/meps\/en\/118859/);
    assert.match(html, /Tilly Metz/);
    assert.equal((html.match(/class="ep-country"/g) || []).length, 27);
    assert.equal((html.match(/class="ep-dot"/g) || []).length > 27, true);
});

test('opening from the shortcut can retry a failed request and render the snapshot', async (t) => {
    let calls = 0;
    t.mock.method(globalThis, 'fetch', async (url) => {
        assert.equal(url, '/public/data/european_parliament_v1.json');
        calls += 1;
        return calls === 1 ? { ok: false } : { ok: true, json: async () => data };
    });
    let dialog;
    const slot = { isConnected: true, innerHTML: '', removeAttribute: (key) => assert.equal(key, 'aria-busy') };
    const modal = { open: (panel) => { dialog = panel; } };
    const root = { querySelector: (selector) => selector === '[data-european-parliament]' ? slot : null };
    await openEuropeanParliament({ modal, root });
    assert.equal(dialog.title, '유럽의회');
    assert.match(slot.innerHTML, /불러오지 못했습니다/);
    await openEuropeanParliament({ modal, root });
    assert.match(slot.innerHTML, /회원국별 의석/);
    assert.equal(calls, 2);
});
