import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';

import { midtermEditorialHtml } from '../country-explorer/special/usa-midterm-editorial.js';

const asset = (name) => JSON.parse(readFileSync(new URL(`../../../public/data/${name}.json`, import.meta.url)));
const watch = asset('usa_midterm_editorial_watchlist_v1');
const analysis = asset('usa_midterm_analysis_v1');
const governors = asset('usa_governors_dashboard_v1').states;

test('editorial entries point to published results or an official profile and cite a dated source when known', () => {
    const races = new Set(Object.values(analysis.states).flatMap(({ races }) => races.map(({ race_id }) => race_id)));
    const seen = new Set();
    for (const row of [...watch.districts, ...watch.statewide, ...watch.people]) {
        const id = row.name ? [row.state, row.office, row.name].join(':') : row.race_id;
        assert.ok(!seen.has(id), id);
        seen.add(id);
        assert.ok(row.reason_ko);
        if (row.race_id) assert.ok(races.has(row.race_id), row.race_id);
        else assert.match(row.profile_url, /^https:\/\/[^/]+\.gov\//);
        const sources = row.source_ids.map((key) => watch.sources[key]);
        assert.ok(sources.some((source) => source?.kind === 'pre' || source?.kind === 'post'), id);
        for (const source of sources) {
            assert.match(source.url, /^https:\/\//);
            if (!source.published_on) continue;
            assert.match(source.published_on, /^2026-\d{2}-\d{2}$/);
            assert.ok(source.published_on <= watch.reviewed_on);
            assert.ok(source.kind === 'pre' ? source.published_on <= '2026-11-03' : source.published_on >= '2026-11-03');
        }
    }
});

test('the editorial list renders source phases and only links an existing election for eligible people', () => {
    const html = midtermEditorialHtml(watch, governors);
    assert.ok(html.includes(`주목 지역구 ${watch.districts.length}곳`));
    assert.match(html, /data-news-focus="USA:MN:house:01"/);
    assert.match(html, /data-news-focus="USA:NE:house:02"/);
    assert.match(html, /data-news-focus="USA:NC:house:09"/);
    assert.match(html, /주목 의원·당선인 10명/);
    assert.match(html, /주목 연방상원 선거 12곳/);
    assert.match(html, /주목 주지사 선거 11곳/);
    assert.match(html, /data-midterm-media-filter="state"/);
    assert.match(html, /data-midterm-media-filter="group"/);
    assert.match(html, /data-midterm-focus="USA:GA:governor"/);
    for (const district of ['07','08','10']) {
        assert.ok(html.includes(`data-midterm-focus="USA:PA:house:${district}"`));
    }
    for (const phase of ['선거 전 평가', '선거 후 보도·분석', '공식 발표']) assert.ok(html.includes(phase));
    assert.match(html, /data-midterm-focus="USA:LA:house:06"/);
    assert.match(html, /data-midterm-focus="USA:TX:senate"/);
    assert.match(html, /https:\/\/www\.schumer\.senate\.gov\//);
    assert.doesNotMatch(html, /data-midterm-focus="USA:NY:senate"/);
    assert.equal(midtermEditorialHtml(null, governors), '');
});
