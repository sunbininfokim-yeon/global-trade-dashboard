import {
    bandLabel, bestPathIndex, categoryLabels, companyId, companyPaths, industryGroups,
    krxCode, observationBands, positionedNodes,
} from './model.mjs?v=1';

const DATA_URL = '/public/data/industry_relations_v1.json';
const contexts = new WeakMap();
const marketLabels = { KOSPI: '코스피', KOSDAQ: '코스닥', KRX: 'KRX' };
const decimals = new Intl.NumberFormat('ko-KR', { maximumFractionDigits: 1 });
let loadPromise;

function loadCatalogue() {
    if (!loadPromise) {
        loadPromise = fetch(DATA_URL).then((response) => {
            if (!response.ok) throw new Error('Industry catalogue unavailable');
            return response.json();
        }).then((data) => {
            if (data.schema !== 'calculator_industry_relations_v1') throw new Error('Unsupported industry catalogue');
            return data;
        }).catch((error) => {
            loadPromise = undefined;
            throw error;
        });
    }
    return loadPromise;
}

function style() {
    if (document.getElementById('industry-relations-style')) return;
    const link = document.createElement('link');
    link.id = 'industry-relations-style';
    link.rel = 'stylesheet';
    link.href = new URL('view.css?v=2', import.meta.url).href;
    document.head.append(link);
}

function element(tag, text = '', className = '') {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    if (className) el.className = className;
    return el;
}

function menu(label, options, value, onChange) {
    const field = element('label', '', 'ir-field');
    field.append(element('span', label));
    const select = element('select');
    for (const option of options) {
        const entry = element('option', option.name);
        entry.value = option.id;
        select.append(entry);
    }
    select.value = value;
    select.addEventListener('change', () => onChange(select.value));
    field.append(select);
    return field;
}

function toggleGroup(label, options, value, onChange) {
    const bar = element('div', '', 'ir-toggles');
    bar.setAttribute('role', 'group');
    bar.setAttribute('aria-label', label);
    for (const item of options) {
        const button = element('button', item.name);
        button.type = 'button';
        button.dataset.irOption = item.id;
        button.setAttribute('aria-pressed', String(item.id === value));
        button.addEventListener('click', () => onChange(item.id));
        bar.append(button);
    }
    return bar;
}

function stageNumber(offset, kind) {
    if (!offset) return '선택 기업';
    const depth = Math.abs(offset) + '차';
    if (kind !== 'supply') return depth + ' 연결';
    return depth + (offset < 0 ? ' 고객·발주처' : ' 공급·협력사');
}

function graph(data, path, focus, centered) {
    const viewport = element('div', '', 'ir-viewport');
    viewport.setAttribute('role', 'region');
    viewport.setAttribute('aria-label', '기업 관계도');
    viewport.tabIndex = 0;
    const row = element('ol', '', centered ? 'ir-graph ir-centered' : 'ir-graph');
    const chars = positionedNodes(path, focus);
    const span = Math.max(...chars.map(({ offset }) => Math.abs(offset)), 1);
    row.style.setProperty('--ir-side', String(span));
    for (const { id, offset, previous } of chars) {
        const node = data.nodes[id];
        const card = element('li', '', offset ? 'ir-node' : 'ir-node ir-focus');
        if (centered) card.style.gridColumn = String(span + 1 + offset);
        if (previous) card.dataset.connected = 'true';
        const sideStep = offset < 0 ? path.steps[path.nodes.indexOf(id)] : previous;
        card.append(element('span', stageNumber(offset, sideStep?.category), 'ir-stage'),
            element('strong', node.name));
        const subtitle = node.code ? `${marketLabels[node.market] ?? 'KRX'} · ${node.code}` : '비상장·브랜드';
        card.append(element('small', subtitle));
        // 다른 기업 블록을 누르면 기업 가치 계산기에서 그 기업을 연다
        if (offset && typeof window.finOpenCompany === 'function') {
            card.classList.add('ir-link');
            card.tabIndex = 0;
            card.setAttribute('role', 'button');
            card.title = `${node.name} 열기`;
            const go = () => window.finOpenCompany({ stock_code: node.code, name: node.name });
            card.addEventListener('click', go);
            card.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
        }
        row.append(card);
    }
    viewport.append(row);
    if (centered) {
        const centerOnFrame = () => requestAnimationFrame(() => {
            const card = row.querySelector('.ir-focus');
            if (viewport.isConnected && card && viewport.clientWidth) {
                viewport.scrollLeft = card.offsetLeft + card.offsetWidth / 2 - viewport.clientWidth / 2;
            }
        });
        const stylesheet = document.getElementById('industry-relations-style');
        if (stylesheet && !stylesheet.sheet) {
            stylesheet.addEventListener('load', centerOnFrame, { once: true });
        }
        centerOnFrame();
    }
    return viewport;
}

function proofs(data, path) {
    const list = element('ul', '', 'ir-proofs');
    for (const step of path.steps) {
        const item = element('li');
        item.append(element('strong', `${data.nodes[step.from].name} → ${data.nodes[step.to].name}`));
        const explain = element('span', `${step.label} · ${step.note}`);
        item.append(explain);
        const link = element('a', '근거 보기 ↗');
        try {
            const url = new URL(step.source);
            if (url.protocol === 'https:') {
                link.href = url.href;
                link.target = '_blank';
                link.rel = 'noopener noreferrer';
                item.append(link);
            }
        } catch {
            // The graph still has the disclosure label when a source URL is absent.
        }
        list.append(item);
    }
    return list;
}

function percentage(x) {
    return decimals.format(100 * x) + '%';
}

function measureStatus(validation) {
    if (!validation) return '방향 예측 검증 자료 없음';
    if (validation.state === 'no_eligible_window') return '방향 검증 표본 부족';
    const chosen = bandLabel(validation.selected.join('-'));
    const independent = validation.independent ? ` · 비중첩 최대 ${validation.independent}개` : '';
    const text = validation.state === 'watch' ? '관찰 후보' : '검증 기준 미통과';
    return `${chosen} 탐색 · ${text}${independent}`;
}

function renderStats(out, data, path, state) {
    if (!path.measures.length) {
        out.textContent = '이 관계에 연결된 주가 관측 자료가 없습니다.';
        out.className = 'ir-note';
        return;
    }
    const selectedIndex = Math.min(state.measure ?? 0, path.measures.length - 1);
    const measure = path.measures[selectedIndex];
    const bands = observationBands(data, measure);
    const selected = bands.find((b) => b.key === state.band) ?? bands[0];
    const driver = `${measure.driver} → ${measure.target_name}`;
    const details = element('div', '', 'ir-stats');
    const change = (key, value) => {
        state[key] = value;
        renderStats(out, data, path, state);
        out.querySelector(`[data-ir-stat-control="${key}"]`)?.focus();
    };
    details.append(element('h3', '주가 관측 시차'));
    if (path.measures.length > 1) {
        const control = menu('비교 구간', path.measures.map((m, i) => ({
            id: String(i), name: `${m.driver} → ${m.target_name}`,
        })), String(selectedIndex), (id) => change('measure', Number(id)));
        control.querySelector('select').dataset.irStatControl = 'measure';
        details.append(control);
    } else {
        details.append(element('p', driver, 'ir-stat-pair'));
    }
    const bandControl = toggleGroup('관측 시차', bands.map((b) => ({ id: b.key, name: bandLabel(b.key) })),
        selected.key, (key) => {
            state.band = key;
            renderStats(out, data, path, state);
            out.querySelector(`[data-ir-option="${key}"]`)?.focus();
        });
    details.append(bandControl);
    const line = element('p', selected.n === undefined ? '이 구간에 비교 가능한 자료가 없습니다.' :
        `상승 ${percentage(selected.up)} · 하락 ${percentage(selected.down)} · 조정 상관 ${selected.r.toFixed(2)} · ${selected.n}개 관측일`);
    line.setAttribute('aria-live', 'polite');
    details.append(line);
    for (const [key, label] of [['on_strong_source', '선행 수익률 상위 25%'], ['on_weak_source', '선행 수익률 하위 25%']]) {
        const sample = selected[key];
        if (sample) {
            const [count, up, down] = sample;
            details.append(element('p', `${label} · 이후 상승 ${percentage(up)} · 하락 ${percentage(down)} · ${count}개`, 'ir-note'));
        }
    }
    details.append(element('p', measureStatus(measure.validation), 'ir-note'),
        element('p', `최근 1년 종가 관측 · ${measure.as_of} 기준 · 결과 구간 중첩 포함`, 'ir-note'));
    out.replaceChildren(details);
}

const sideFilters = [
    { id: 'all', name: '모든 경로' },
    { id: 'customer', name: '고객·발주처 쪽' },
    { id: 'supplier', name: '공급·협력사 쪽' },
];

function renderExplorer(root, data, state) {
    const portfolio = state.mode === 'portfolio';
    const groups = portfolio ? industryGroups(data, state.codes) : [];
    if (portfolio && !groups.length) {
        root.replaceChildren(element('p', state.codes.length ? '보유 종목의 공개 관계 자료가 없습니다.' :
            '보유 종목을 추가하면 산업별 연결이 표시됩니다.', 'ir-note'));
        return;
    }

    const panel = element('div', '', 'ir-panel');
    const rerender = (change) => {
        Object.assign(state, change);
        renderExplorer(root, data, state);
    };
    let group;
    if (portfolio) {
        group = groups.find(({ id }) => id === state.theme) ?? groups[0];
        state.theme = group.id;
        if (!group.holdings.includes(state.focus)) state.focus = group.holdings[0];
        panel.append(toggleGroup('산업 선택', groups, group.id, (id) => {
            rerender({ theme: id, route: null, category: null, measure: 0 });
            root.querySelector(`[data-ir-option="${id}"]`)?.focus();
        }));
        if (group.holdings.length > 1) {
            panel.append(menu('보유 기업', group.holdings.map((id) => ({ id, name: data.nodes[id].name })),
                state.focus, (id) => rerender({ focus: id, route: null, category: null, measure: 0 })));
        }
    }

    const all = companyPaths(data, state.focus, group?.id);
    if (!all.length) {
        root.replaceChildren(element('p', '공개 근거가 정리된 기업 연결이 없습니다.', 'ir-note'));
        return;
    }
    const categories = Object.entries(categoryLabels)
        .filter(([id]) => all.some((p) => p.category === id))
        .map(([id, name]) => ({ id, name }));
    state.category = categories.find(({ id }) => id === state.category)?.id ?? categories[0].id;
    const byCategory = all.filter((p) => p.category === state.category);
    const sideMatches = {
        customer: byCategory.filter((p) => p.steps[p.nodes.indexOf(state.focus) - 1]?.category === 'supply'),
        supplier: byCategory.filter((p) => p.steps[p.nodes.indexOf(state.focus)]?.category === 'supply'),
    };
    const directions = sideFilters.filter(({ id }) => id === 'all' || sideMatches[id].length);
    state.side = directions.some(({ id }) => id === state.side) ? state.side : 'all';
    const visible = sideMatches[state.side] ?? byCategory;
    const path = visible.find(({ id }) => id === state.route) ?? visible[bestPathIndex(visible, state.focus)];
    if (state.route !== path.id) state.measure = 0;
    state.route = path.id;
    if (categories.length > 1) panel.append(toggleGroup('관계 유형', categories, state.category, (id) => {
        rerender({ category: id, side: 'all', route: null, measure: 0 });
        root.querySelector(`[data-ir-option="${id}"]`)?.focus();
    }));
    if (!portfolio && directions.length === 3) {
        panel.append(toggleGroup('연결 방향', directions, state.side, (id) => {
            rerender({ side: id, route: null, measure: 0 });
            root.querySelector(`[data-ir-option="${id}"]`)?.focus();
        }));
    }
    if (visible.length > 1) {
        const pathMenu = menu('연결 경로', visible.map((p) => ({
            id: p.id, name: p.nodes.map((id) => data.nodes[id].name).join(' → ') + ` · ${p.steps.at(-1).label}`,
        })), path.id, (id) => {
            rerender({ route: id, measure: 0 });
            root.querySelector('[data-ir-path-select]')?.focus();
        });
        pathMenu.querySelector('select').dataset.irPathSelect = '';
        panel.append(pathMenu);
    }
    if (path.tags?.length) panel.append(element('p', path.tags.join(' · '), 'ir-note'));
    panel.append(graph(data, path, state.focus, !portfolio), proofs(data, path));
    const measures = element('div');
    renderStats(measures, data, path, state);
    panel.append(measures);
    root.replaceChildren(panel);
}

async function open(root, state, onLoad) {
    root.replaceChildren(element('p', '연관 기업 자료를 불러오는 중…', 'ir-note'));
    try {
        const data = await loadCatalogue();
        if (contexts.get(root) !== state || !root.isConnected) return;
        onLoad(data);
    } catch {
        if (contexts.get(root) !== state || !root.isConnected) return;
        const retry = element('button', '다시 불러오기', 'ir-retry');
        retry.type = 'button';
        retry.addEventListener('click', () => open(root, state, onLoad));
        root.replaceChildren(element('p', '연관 기업 자료를 불러오지 못했습니다.', 'ir-note'), retry);
    }
}

export function mountPortfolio(root, symbols) {
    style();
    const codes = [...new Set(symbols.map(krxCode).filter(Boolean))].sort();
    const before = contexts.get(root);
    if (before && before.codes.join() === codes.join()) return;
    const state = { mode: 'portfolio', codes, theme: before?.theme, focus: before?.focus };
    contexts.set(root, state);
    const section = element('section', '', 'fin-block fin-block-wide ir-box');
    const body = element('div');
    section.append(element('h2', '산업별 연관기업'), body);
    root.replaceChildren(section);
    if (!codes.length) {
        body.append(element('p', '국내 보유 종목을 추가하면 산업별 연결이 표시됩니다.', 'ir-note'));
        return;
    }
    contexts.set(body, state);
    open(body, state, (data) => renderExplorer(body, data, state));
}

export function mountCompany(root, instrument) {
    style();
    const code = krxCode(instrument.yahoo);
    if (!code && !instrument.unlisted) {
        root.replaceChildren();
        return;
    }
    const details = element('details', '', 'fin-block fin-block-wide ir-box');
    const summary = element('summary', '연관 기업 · 공급망');
    const body = element('div');
    details.append(summary, body);
    root.replaceChildren(details);
    const state = { mode: 'company', focus: null };
    contexts.set(body, state);
    details.addEventListener('toggle', () => {
        if (!details.open || state.loaded) return;
        state.loaded = true;
        open(body, state, (data) => {
            state.focus = companyId(data, instrument);
            if (!state.focus) {
                body.replaceChildren(element('p', '공개 근거가 정리된 기업 연결이 없습니다.', 'ir-note'));
                return;
            }
            renderExplorer(body, data, state);
        });
    });
}
