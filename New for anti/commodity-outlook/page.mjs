import { SCOPES, TYPES, autoStatus, blocksHtml, defaults, esc, noticesHtml, parseState, policiesHtml, releasesHtml, stateQuery, withAuto } from './outlook.mjs?v=3';

const $ = (id) => document.getElementById(id);
const load = async (name) => {
    const res = await fetch(`/public/data/${name}.json`, { cache: 'no-cache' });
    if (!res.ok) throw new Error(`${name} ${res.status}`);
    return res.json();
};

let doc;
let state;
let items = [];
let measures = null;
let notices = null;
let noticesState = '불러오는 중';
let itemsState = '불러오는 중';
let measuresState = '불러오는 중';

const buttons = (host, rows, current) => {
    host.innerHTML = rows.map(([value, label]) => `<button type="button" data-value="${esc(value)}" aria-pressed="${value === current}">${esc(label)}</button>`).join('');
};

function render() {
    const sector = doc.sectors.find((s) => s.id === state.sector);
    buttons($('sectors'), doc.sectors.map((s) => [s.id, s.label_ko]), state.sector);
    buttons($('commodities'), [['', '전체'], ...sector.commodities.map((c) => [c, doc.commodity_labels[c]])], state.commodity);
    buttons($('types'), [['', '전체'], ...Object.entries(TYPES)], state.type);
    buttons($('grounds'), [['', '전체'], ...Object.entries(SCOPES)], state.ground);
    $('institution').value = state.institution;
    const today = new Date().toLocaleDateString('sv-SE');
    $('blocks').innerHTML = blocksHtml(doc, state, items, today);
    $('policies').innerHTML = measures ? policiesHtml(doc, measures, state, today, notices || []) : `<p class="empty">${esc(measuresState)}</p>`;
    $('notices').innerHTML = notices ? noticesHtml(doc, state, notices) : `<p class="empty">${esc(noticesState)}</p>`;
    $('news').innerHTML = itemsState ? `<p class="empty">${esc(itemsState)}</p>` : releasesHtml(doc, state, items);
}

function set(patch) {
    state = { ...state, ...patch };
    history.replaceState(null, '', `${location.pathname}${stateQuery(state)}`);
    render();
}

function choose(id, patch) {
    $(id).addEventListener('click', (e) => {
        const value = e.target.closest('button')?.dataset.value;
        if (value === undefined) return;
        set(patch(value));
        // The filter bar stays on screen; a new selection starts from its first block.
        if (id === 'sectors' || id === 'commodities') {
            const top = $('block-section').getBoundingClientRect().top;
            if (top < 0) window.scrollBy(0, top - document.querySelector('.filters').offsetHeight);
        }
        // Re-rendering replaces the pressed button; keep the keyboard where it was.
        [...$(id).querySelectorAll('button')].find((b) => b.dataset.value === value)?.focus();
    });
}

async function start() {
    let autos = [];
    try {
        [doc, ...autos] = await Promise.all([load('commodity_outlooks_v1'), ...['commodity_outlooks_auto_v1', 'commodity_outlooks_wasde_cmo_v1'].map((name) => load(name).catch(() => null))]);
        doc = autos.reduce(withAuto, doc);
    } catch {
        $('status').textContent = '보고서 자료를 불러오지 못했습니다. 잠시 뒤 새로 고치세요.';
        return;
    }
    state = parseState(location.search, doc);
    $('institution').insertAdjacentHTML('beforeend', Object.entries(doc.institutions).map(([id, i]) => `<option value="${esc(id)}">${esc(i.name_ko)} (${esc(i.name)})</option>`).join(''));
    choose('sectors', (sector) => ({ sector, commodity: defaults.commodity }));
    choose('commodities', (commodity) => ({ commodity }));
    choose('types', (type) => ({ type }));
    choose('grounds', (ground) => ({ ground }));
    $('institution').addEventListener('change', (e) => set({ institution: e.target.value }));
    $('status').textContent = `전망 수치 정리 기준 ${doc.as_of} · ${autoStatus(doc, autos)}`;
    ['block', 'policy', 'news'].forEach((id) => { $(`${id}-section`).hidden = false; });
    render();
    load('commodity_policy_news_v1').then((d) => { notices = d.items; }, () => { noticesState = '발표 목록을 불러오지 못했습니다.'; }).then(render);
    load('commodity_measures_v1').then((d) => { measures = d; }, () => { measuresState = '정책 자료를 불러오지 못했습니다.'; }).then(render);
    load('commodity_reports_v1').then((d) => { items = d.items; itemsState = ''; }, () => { itemsState = '발표 목록을 불러오지 못했습니다.'; }).then(render);
}

start();
