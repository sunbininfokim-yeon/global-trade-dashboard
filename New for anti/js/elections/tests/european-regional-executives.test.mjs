import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { renderCountryShell } from '../country-explorer/country-shell.js';
import { regionalExecutiveAreaHtml, regionalExecutiveFill, regionalExecutiveIndex, regionalExecutivesHtml }
    from '../country-explorer/special/regional-executives.js';

const load = (path) => JSON.parse(readFileSync(new URL(`../../../public/data/${path}`, import.meta.url)));
const snapshot = load('elections_regional_executives_v1.json');
const profile = (country) => ({ ...snapshot.countries[country], as_of: snapshot.as_of });

test('French departments resolve to one elected regional authority and a sourced color', () => {
    const data = profile('FRA');
    const regions = data.groups.flatMap(({ regions }) => regions);
    assert.equal(regions.length, 18);
    const index = regionalExecutiveIndex(data);
    const codes = load('admin1/FRA.json').features.map(({ properties }) => properties.code);
    assert.equal(index.size, codes.length);
    assert.ok(codes.every((code) => regionalExecutiveFill(data, index.get(code))?.length === 4));
    const paris = index.get('FR-75');
    assert.equal(paris.id, 'FR-11');
    assert.match(regionalExecutiveAreaHtml(data, paris), /Valérie Pécresse/);
    assert.match(regionalExecutiveAreaHtml(data, index.get('FR-83')), /François de Canson/);
    assert.match(regionalExecutivesHtml(data), /마요트 의회 의장/);
    assert.match(regionalExecutivesHtml(data), /사회당 \(PS\) 4곳/);
});

test('British regions keep NI co-leaders and exclude London lookalikes or areas without a verified mayor', () => {
    const data = profile('GBR');
    assert.deepEqual(data.groups.map(({ regions }) => regions.length), [3, 14]);
    const index = regionalExecutiveIndex(data);
    assert.equal(index.get('GB-LND').id, 'london');
    assert.equal(index.get('GB-DRY').id, 'northern_ireland');
    assert.equal(index.get('GB-EDH').id, 'scotland');
    assert.equal(index.get('GB-CGN').id, 'wales');
    assert.equal(index.get('GB-CAM').id, 'cambridgeshire');
    assert.equal(index.get('GB-NSM'), undefined);
    assert.notDeepEqual(regionalExecutiveFill(data, index.get('GB-CAM')), regionalExecutiveFill(data, index.get('GB-LND')));
    const northernIreland = regionalExecutiveAreaHtml(data, index.get('GB-DRY'));
    assert.match(northernIreland, /Michelle O’Neill/);
    assert.match(northernIreland, /Emma Little-Pengelly/);
    assert.match(northernIreland, /background:#15803d/);
    assert.match(northernIreland, /background:#d97706/);
});

test('European country entry points keep constitutions distinct and split the chambers', () => {
    for (const iso3 of ['GBR', 'FRA']) {
        const country = { iso3, personnel: load(`personnel/${iso3}.json`), regional_executives: profile(iso3) };
        const root = { innerHTML: '', querySelector: () => null, querySelectorAll: () => [] };
        let dialog;
        const shell = renderCountryShell(root, { country, modal: { open: (value) => { dialog = value; } } });
        for (const key of ['office_pm', 'executive', 'house', 'senate', 'local_gov', 'politics_news']) {
            assert.ok(root.innerHTML.includes(`data-election-tab="${key}"`), key);
        }
        assert.equal(root.innerHTML.includes('data-election-tab="office_president"'), iso3 === 'FRA');
        shell.openSection('legislature');
        assert.equal(dialog.title, '하원');
        assert.match(dialog.body, iso3 === 'FRA' ? /국민의회/ : /하원\(서민원\)/);
        shell.openSection('senate');
        assert.equal(dialog.title, '상원');
        assert.match(dialog.body, iso3 === 'FRA' ? /348/ : /상원\(귀족원\)/);
        shell.openSection('local_gov');
        assert.match(dialog.body, /elections-party-dot/);
        if (iso3 === 'GBR') assert.match(dialog.body, /자치의회/);
    }
});
