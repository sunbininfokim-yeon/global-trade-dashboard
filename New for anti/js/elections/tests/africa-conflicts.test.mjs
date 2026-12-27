import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { selection, records, mineNews, deskHtml } from '../africa/index.js';

import { boundaries, watchHtml, relatedHtml } from '../africa/board.js';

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
            for (const key of row.also || []) assert.ok(keys.has(key) && key !== row.site);
        }
    }
});

test('resource links use real facilities with matching countries and commodities', () => {
    for (const country of data.countries) {
        const facilities = read('resource_monitor/countries/' + country.iso);
        const html = deskHtml(data, { country }, 'mines');
        assert.equal((html.match(/href="\/resource_monitor\?/g) || []).length, country.sites.length);
        for (const site of country.sites) {
            assert.ok(records(country, site, false).length);
            if (site.facility === null) {
                const local = deskHtml(data, { country, site }, 'mines');
                assert.ok(local.includes('conflict=' + site.key));
                assert.doesNotMatch(local, /facility=|commodity=undefined/);
                continue;
            }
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
    const offline = deskHtml(data, pick, 'news', null);
    assert.match(offline, /연결하지 못했습니다/);
    assert.match(offline, /붕구 금광 직원 수송 차량 피습/);
    const item = { facilities: [{ id: pick.site.facility, iso3: 'BFA' }], title: '<script>', agency: 'A & B', url: 'https://example.org/test' };
    const html = deskHtml(data, pick, 'news', { generated_at: data.reviewed, items: [item, { ...item, url: 'javascript:alert(1)' }] });
    assert.match(html, /&lt;script&gt;/);
    assert.doesNotMatch(html, /javascript:|<script>/);
});

test('mine assessments, regional claims and research notes have resolvable sources', () => {
    for (const country of data.countries) {
        const notes = country.sites.map((s) => s.assessment);
        if (country.brief) notes.push(country.brief, ...country.fronts, ...country.library, ...country.economy);
        for (const item of notes) {
            assert.ok(item.text && item.refs.length);
            assert.ok(!item.date || item.date <= data.reviewed);
            for (const ref of item.refs) assert.equal(new URL(data.sources[ref][1]).protocol, 'https:');
        }
        for (const front of country.fronts || []) {
            assert.ok(front.date && front.line && front.update);
            for (const key of front.sites) assert.ok(country.sites.some((s) => s.key === key));
        }
    }
});

test('the regional view separates the two Kivus and identifies disputed control', () => {
    const drc = selection(data, 'COD');
    const north = deskHtml(data, drc, 'overview', null, '북키부');
    assert.match(north, /마시시·루바야/);
    assert.doesNotMatch(north, /상게·우비라/);
    const south = deskHtml(data, drc, 'overview', null, '남키부');
    assert.match(south, /도시 통제 논쟁/);
    assert.match(deskHtml(data, drc, 'overview', null, '남키부', 'minembwe'), /트위르와네호/);
    assert.doesNotMatch(south, /data-mine="rubaya"/);
    const reports = deskHtml(data, drc, 'reports');
    for (const source of ['AU·유엔', '미국', '영국', '프랑스', '러시아', '현장']) assert.ok(reports.includes(source));
});

test('historical mine tax estimates are scoped and dated', () => {
    const rubaya = deskHtml(data, selection(data, 'COD', 'rubaya'), 'mines');
    assert.match(rubaya, /2024년.*80만 달러/);
    assert.doesNotMatch(rubaya, /30%/);
    const lomera = deskHtml(data, selection(data, 'COD', 'lomera'), 'mines');
    assert.match(lomera, /2025년.*30%/);
    assert.doesNotMatch(lomera, /80만 달러/);
});

test('shared mine investigations appear once in the full report and under both named sites', () => {
    const drc = selection(data, 'COD');
    const report = deskHtml(data, drc, 'full');
    assert.equal((report.match(/<li>/g) || []).length, drc.country.events.length);
    assert.equal((report.match(/class="af-mine"/g) || []).length, drc.country.sites.length);
    const title = '국제앰네스티가 광부 강제노동과 밀반출 조사 발표';
    assert.equal(report.split(title).length, 2);
    for (const key of ['lomera', 'rubaya', 'namoya']) {
        const { site } = selection(data, 'COD', key);
        assert.equal(records(drc.country, site, true).some((e) => e.title === title), key !== 'namoya');
    }
});

test('every front has one selectable note, sourced actors and an in-range reference point', () => {
    const selected = selection(data, 'COD');
    const { country } = selected;
    const checkPoint = (point) => {
        assert.ok(point.lon >= 25 && point.lon <= 32 && point.lat >= -5 && point.lat <= 0);
        assert.ok(point.refs.length && point.refs.every((r) => data.sources[r]));
    };
    for (const site of country.sites) {
        checkPoint(site.point);
        if (site.facility) {
            const { location } = read('resource_monitor/countries/COD').find((s) => s.id === site.facility);
            assert.equal(location.lon, site.point.lon);
            assert.equal(location.lat, site.point.lat);
        }
    }
    for (const f of country.fronts) {
        if (typeof f.anchor === 'string') assert.ok(f.sites.includes(f.anchor));
        else checkPoint(f.anchor);
        const html = deskHtml(data, selected, 'overview', null, '', f.id);
        assert.equal((html.match(/data-front="/g) || []).length, 6);
        assert.equal((html.match(/class="af-gem"/g) || []).length, 5);
        assert.ok(html.includes('data-focus-front="' + f.id + '"'));
        assert.ok(html.includes(f.update));
        assert.equal(html.includes('class="af-vs"'), f.relation.sides.length === 2);
        assert.ok(f.relation.refs.length && f.relation.refs.every((k) => data.sources[k]));
        assert.ok(f.actors.every((id) => country.actors.some((a) => a.id === id)));
        assert.doesNotMatch(html, /NaN|undefined/);
    }
    const svg = boundaries(null, read('resource_provinces/COD'));
    assert.equal((svg.match(/<path/g) || []).length, 2);
});

test('actor estimates and dated public roles are study guides with direct evidence', () => {
    const selected = selection(data, 'COD');
    const { actors, people, fronts } = selected.country;
    assert.equal(new Set(actors.map((a) => a.id)).size, actors.length);
    assert.equal(new Set(people.map((p) => p.latin)).size, people.length);
    for (const a of actors) {
        assert.ok(a.base && a.who && a.stake && a.why && a.support && a.size && a.asOf <= data.reviewed);
        assert.ok(a.leaders.length && a.leaders.every((name) => people.some((p) => p.latin === name)));
        assert.ok(a.aliases.length && a.refs.length && a.refs.every((key) => data.sources[key]));
    }
    for (const p of people) {
        assert.ok(p.aliases.length && p.roles.length);
        assert.ok(p.fronts.every((id) => fronts.some((f) => f.id === id)));
        for (const r of p.roles) assert.ok(r.asOf <= data.reviewed && r.refs.length && r.refs.every((key) => data.sources[key]));
    }
    for (const view of ['guide', 'full']) {
        const html = deskHtml(data, selected, view);
        assert.equal((html.match(/class="af-actor"/g) || []).length, actors.length);
        assert.match(html, /3,500~4,500명/);
        assert.match(html, /2,500~3,000명/);
        assert.match(html, /S\/2026\/466/);
        assert.doesNotMatch(html, /undefined/);
    }
    const local = deskHtml(data, selected, 'people', null, '', '', 'rutshuru');
    assert.match(local, /은데제/);
    assert.doesNotMatch(local, /카바레 3세/);
});

test('the automatic inbox only shows relevant candidates, independent of reviewed claims', () => {
    const country = data.countries[0];
    const watch = read('africa_watch_v1');
    assert.equal(watch.iso, country.iso);
    const unique = new Set();
    for (const item of watch.items) {
        assert.equal(new URL(item.url).origin, new URL(watch.sources[item.source].url).origin);
        assert.ok(item.fronts.every((key) => country.fronts.some((f) => f.id === key)));
        assert.ok(item.actors.every((key) => country.actors.some((a) => a.id === key)));
        assert.ok(item.people.every((key) => country.people.some((p) => p.latin === key)));
        assert.ok(!unique.has(item.url));
        unique.add(item.url);
    }
    const demo = { ...watch, items: ['masisi','sange'].map((key) => ({
        source:'un', fronts:[key], signals:[], people:[], title:key, date:'2026-12-20'
    })) };
    const html = watchHtml(demo,'masisi',(_,title) => title, country);
    assert.match(html,/masisi/);
    assert.doesNotMatch(html,/sange/);
    assert.match(watchHtml(null), /불러오지 못했습니다/);
});

test('regional desks separate attributed claims, geography and national candidates', () => {
    const watch = read('africa_watch_v1');
    for (const iso of ['SDN','MOZ','COD']) {
        const pick = selection(data, iso);
        const { country } = pick;
        const html = deskHtml(data, pick, 'support');
        assert.ok(country.support.length >= 3);
        for (const row of country.support) {
            assert.ok(row.provider && row.recipient && row.date <= data.reviewed);
            assert.ok(html.includes(row.provider) && html.includes(row.recipient));
            assert.ok(row.refs.length && row.refs.every((k) => html.includes(data.sources[k][0])));
            if (row.disputed) assert.match(row.text, /부인/);
        }
        if (iso === 'COD') continue;
        const region = deskHtml(data, pick, 'region');
        assert.ok(region.includes(country.regional.title));
        assert.doesNotMatch(region, /undefined|NaN/);
        assert.ok(read('resource_provinces/' + iso).features.some((f) => f.properties.code === country.regional.province));
        const candidate = watch.countries[iso];
        assert.equal(candidate.iso, iso);
        for (const item of candidate.items) {
            assert.equal(new URL(item.url).origin, new URL(candidate.sources[item.source].url).origin);
            assert.ok(item.fronts.every((id) => country.sites.some((s) => s.key === id)));
            const extra = iso === 'SDN' ? ['splmn'] : ['naparama','rdf'];
            assert.ok(item.actors.every((id) => country.actors.some((a) => a.id === id) || extra.includes(id)));
        }
        for (const s of country.sites) {
            assert.ok(s.point.refs.every((ref) => data.sources[ref]));
            assert.ok(region.includes(s.point.label));
        }
        if (iso === 'SDN') assert.match(region,/지원 의혹/);
        if (iso === 'MOZ') assert.match(region,/남아공 정부 후원이나/);
    }
});

test('article links carry only known labels, a public source and the union of title and text mentions', () => {
    const watch = read('africa_watch_v1');
    for (const snapshot of [watch, ...Object.values(watch.countries)]) {
        const { country } = selection(data, snapshot.iso);
        for (const row of snapshot.items) {
            assert.equal(new URL(row.url).origin, new URL(snapshot.sources[row.source].url).origin);
            assert.ok(['page','rss','preview','title'].includes(row.body));
            assert.ok(!('_rss' in row));
            if (row.translation !== 'pending') assert.match(row.title_ko, /[가-힣]/);
            assert.ok(row.mines.every((id) => country.sites.some((s) => s.key === id)));
            assert.ok(row.people.every((id) => country.people.some((p) => p.latin === id)));
            assert.ok(row.denials.every((id) => row.sponsors.includes(id)));
            for (const [group, labels] of Object.entries(snapshot.labels)) {
                assert.deepEqual(row[group], [...new Set([...row.title_matches[group], ...row.body_matches[group]])]);
                assert.ok(row[group].every((id) => Object.hasOwn(labels, id)));
                if (row.body === 'title') assert.deepEqual(row.body_matches[group], []);
            }
        }
    }
});

test('separate mine and location filters show Korean links, original titles and denial warnings', () => {
    const fixture = { checked:'2026-12-27', sources:{ un:{ label:'UN', url:'https://news.un.org' } },
        labels:{ mines:{ m:'광산' }, regions:{ m:'마을' }, sponsors:{ ae:'UAE' } },
        items:[{ title:'<Original>', title_ko:'광산 기사', body:'preview', mines:['m'], sponsors:['ae'],
            denials:['ae'], body_matches:{ mines:['m'] }, source:'un' },
            { title:'마을 기사', regions:['m'], source:'un' }] };
    const link = (_, title) => title;
    const mine = watchHtml(fixture,'',link,null,'','m');
    assert.match(mine,/광산 기사/);
    assert.match(mine,/&lt;Original&gt;/);
    assert.match(mine,/일부 공개/);
    assert.doesNotMatch(mine,/마을 기사/);
    assert.match(relatedHtml(fixture,'sponsors','UAE',link),/부인 언급/);
    assert.doesNotMatch(watchHtml(fixture,'',link,null,'regions:m'),/광산 기사/);
});

test('country and stance filters apply to the same country, separately from the sponsor list', () => {
    const watch = { checked:'2026-12-27', sources:{ un:{ label:'UN', url:'https://news.un.org' } },
        labels:{ related:{ gb:'영국', ae:'UAE' }, sponsors:{ ae:'UAE' } }, items:[
            { title:'첫 번째 기사', source:'un', related:['gb','ae'], sponsors:['ae'],
                contexts:{ gb:['우려·규탄'], ae:['지원·협력 문맥'] } },
            { title:'두 번째 기사', source:'un', related:['gb','ae'], sponsors:[],
                contexts:{ gb:['중재·외교'], ae:['우려·규탄'] } },
        ] };
    const link = (_, title) => title;
    const filtered = watchHtml(watch,'',link,null,'related:gb','',true,'우려·규탄');
    assert.match(filtered,/첫 번째 기사/);
    assert.doesNotMatch(filtered,/두 번째 기사/);
    assert.match(filtered,/영국 · 우려·규탄 · 1건/);
    assert.doesNotMatch(watchHtml(watch,'',link,null,'sponsors:ae'),/두 번째 기사/);
    assert.match(deskHtml(data, selection(data,'SDN'), 'support'), /data-diplomacy/);
});
