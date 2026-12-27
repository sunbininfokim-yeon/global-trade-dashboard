import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { selection, records, mineNews, deskHtml } from '../africa/index.js';

const read = (path) => JSON.parse(readFileSync(new URL('../../../public/data/' + path + '.json', import.meta.url)));
const data = read('africa_conflicts_v1');

test('each event and political background cites evidence and stays within its country', () => {
    assert.equal(data.schema, 'africa_conflicts_v1');
    assert.equal(new Set(data.countries.map((c) => c.iso)).size, data.countries.length);
    for (const country of data.countries) {
        assert.ok(country.context.length && country.events.length && country.sites.length);
        const keys = new Set(country.sites.map((s) => s.key));
        assert.equal(keys.size, country.sites.length);
        for (const item of [...country.context, ...country.events]) {
            assert.ok(item.title && item.text && item.refs.length);
            for (const ref of item.refs) {
                const [name, href] = data.sources[ref];
                assert.ok(name);
                assert.equal(new URL(href).protocol, 'https:');
            }
        }
        for (const row of country.events) {
            assert.match(row.date, /^\d{4}(-\d{2}(-\d{2})?)?$/);
            assert.ok(row.date <= data.reviewed);
            if (row.site) assert.ok(keys.has(row.site), row.title);
        }
    }
});

test('resource links use real facilities with matching countries and commodities', () => {
    for (const country of data.countries) {
        const facilities = read('resource_monitor/countries/' + country.iso);
        const html = deskHtml(data, { country }, false);
        assert.equal((html.match(/href="\/resource_monitor\?/g) || []).length, country.sites.filter((s) => s.facility).length);
        for (const site of country.sites) {
            assert.ok(records(country, site, false).length);
            if (site.facility === null) continue;
            const match = facilities.find((f) => f.id === site.facility);
            assert.equal(match?.country_iso3, country.iso);
            assert.ok(match.commodities.includes(site.commodity));
            assert.ok(html.includes('facility=' + encodeURIComponent(site.facility)));
        }
    }
});

test('a site filter excludes country events, unrelated mines and other countries', () => {
    const { country, site } = selection(data, 'mli', 'morila');
    assert.equal(country.iso, 'MLI');
    assert.equal(site.name, '모릴라');
    const events = records(country, site, true);
    assert.ok(events.length);
    assert.ok(events.every((e) => e.site === 'morila' && e.news));
    assert.equal(selection(data, 'BFA', 'morila').site, undefined);
    assert.equal(selection(data, 'unknown').country, data.countries[0]);
    const dates = records(country).map((r) => r.date);
    assert.deepEqual(dates, [...dates].sort().reverse());
});

test('automatic articles require both the facility ID and the country, including in the unfiltered view', () => {
    const { country, site } = selection(data, 'COD', 'namoya');
    const row = (id, iso3) => ({ facilities: [{ id, iso3 }] });
    const ok = row(site.facility, 'COD');
    const feed = { items: [row(site.facility, 'COG'), row('unrelated', 'COD'), {}, ok] };
    assert.deepEqual(mineNews(feed, country, site), [ok]);
    assert.deepEqual(mineNews(feed, country), [ok]);
    assert.deepEqual(mineNews(feed, country, selection(data, 'COD', 'rubaya').site), []);
});

test('missing feeds do not remove selected reports and headline HTML stays inert', () => {
    const pick = selection(data, 'BFA', 'boungou');
    const offline = deskHtml(data, pick, true, null);
    assert.match(offline, /연결하지 못했습니다/);
    assert.match(offline, /붕구 금광 직원 수송 차량 피습/);
    const item = { facilities: [{ id: pick.site.facility, iso3: 'BFA' }], title: '<script>', agency: 'A & B', url: 'https://example.org/test' };
    const html = deskHtml(data, pick, true, { generated_at: data.reviewed, items: [item, { ...item, url: 'javascript:alert(1)' }] });
    assert.match(html, /&lt;script&gt;/);
    assert.doesNotMatch(html, /javascript:|<script>/);
});
