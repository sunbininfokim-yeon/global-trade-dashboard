// 노르웨이 전통 유·가스전: one field's life from discovery to shutdown, on the
// resource monitor's map. Rows are the facilities already in countries/NOR.json
// (Global Energy Monitor), so there is no second copy to keep in step.
// Same interface as ResourceStudy; resource-monitor.js draws whichever is active.
(() => {
    const STAGES = {
        discovered: ['발견 · 미개발', [148, 91, 220]],
        development: ['개발 중', [29, 142, 210]],
        operating: ['생산 중', [0, 140, 104]],
        ended: ['중단 · 해체', [125, 135, 148]],
    };
    const SORTS = { name: '이름순', found: '최근 발견순', oil: '원유 생산량순', gas: '가스 생산량순' };
    const COMMODITY = { oil: '원유', gas: '천연가스', NGL: 'NGL', condensate: '콘덴세이트', hydrocarbons: '탄화수소 합계' };
    const BASIS = {
        production: '생산량', 'remaining reserves': '잔여 매장량', 'remaining recoverable reserves': '잔여 회수 가능 매장량',
        'original recoverable reserves': '최초 회수 가능 매장량', '1P reserves': '확인 매장량(1P)', reserves: '매장량', recoverable: '회수 가능량',
        'recoverable resources': '회수 가능 자원량', 'estimated recoverable resources': '추정 회수 가능 자원량', 'gross recoverable': '회수 가능량(전체 지분)',
        estimated: '추정 매장량', 'Estimated resources': '추정 자원량',
        // Classes 4 to 7 of the Norwegian register are contingent resources, not reserves.
        '4F': '조건부 자원량(4F 등급)', '5F': '조건부 자원량(5F 등급)', '5F resources': '조건부 자원량(5F 등급)', '7F': '조건부 자원량(7F 등급)', '2F': '출처 표기 2F 등급',
    };
    const PAGE = 15;
    let rows = null, wells = [], active = false, stage = 'operating', sort = 'oil', picked = '', limit = PAGE;

    const esc = (x) => String(x ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const num = (v) => v.toLocaleString('ko-KR', { maximumFractionDigits: 2 });
    const unit = (u) => ({ 'million Sm³/y': '백만 Sm³/년', 'billion Sm³/y': '십억 Sm³/년', 'million Sm³': '백만 Sm³', 'billion Sm³': '십억 Sm³', 'million tonnes': '백만 톤', 'bbl/d': '배럴/일', 'million boe': '백만 boe', 'million Sm³ o.e.': '백만 Sm³ 석유환산' }[u] || u);
    const stageOf = (f) => (['discovered', 'development', 'operating'].includes(f.status) ? f.status : 'ended');
    const cleanName = (s) => s.trim().replace(/ \(Norway\)$/, '').replace(/ (Oil and Gas|Oil|Gas and Condensate|Gas) Field$/, '');
    const ORDER = ['oil', 'gas', 'NGL', 'condensate'];
    const rank = (m) => (ORDER.indexOf(split(m)[0]) + 9) % 9;
    const split = (m) => { const i = m.basis.indexOf(' / '); return [m.basis.slice(0, i), m.basis.slice(i + 3)]; };
    const yearly = (f, what) => f.metrics.filter((m) => m.kind === 'production' && m.basis === `${what} / production` && m.unit.endsWith('Sm³/y')).sort((a, b) => b.year - a.year)[0];

    const install = (facilities, areas = []) => {
        rows = facilities.filter((f) => f.facility_type === 'oil_gas_field' && f.detail?.production_type === 'conventional' && Number.isFinite(f.location?.lon))
            .map((f) => ({ ...f, label: cleanName(f.name), stage: stageOf(f) }));
        wells = areas.filter((a) => a.iso === 'NOR' && a.theme === 'ep');
    };
    const list = () => {
        const by = {
            name: (a, b) => a.label.localeCompare(b.label, 'nb'),
            found: (a, b) => b.detail.discovery_year - a.detail.discovery_year,
            // A field with no figure goes last; it is not a zero.
            oil: (a, b) => (yearly(b, 'oil')?.value ?? -1) - (yearly(a, 'oil')?.value ?? -1),
            gas: (a, b) => (yearly(b, 'gas')?.value ?? -1) - (yearly(a, 'gas')?.value ?? -1),
        };
        return rows.filter((f) => f.stage === stage).sort((a, b) => by[sort](a, b) || by.name(a, b));
    };
    const current = () => { const f = rows?.find((r) => r.id === picked); return f ? { ...f, pos: [f.location.lon, f.location.lat] } : null; };
    const pick = (id) => { const f = rows.find((r) => r.id === id); if (f) { picked = id; stage = f.stage; } };
    const setStage = (s) => { if (STAGES[s]) { stage = s; picked = ''; limit = PAGE; if (!['operating', 'ended'].includes(s) && ['oil', 'gas'].includes(sort)) sort = 'found'; } };
    const more = () => { limit += PAGE * 3; };
    const bounds = () => {
        const xs = rows.map((f) => f.location.lon), ys = rows.map((f) => f.location.lat);
        return [[Math.min(...xs) - 1, Math.min(...ys) - 0.5], [Math.max(...xs) + 1, Math.max(...ys) + 0.5]];
    };
    const dot = (s) => `<i class="rm-dot" style="--c:rgb(${STAGES[s][1].join(',')})"></i>`;
    const legend = () => Object.entries(STAGES).map(([k, [l]]) => `<span>${dot(k)}${l}</span>`).join('');

    const timeline = (f) => {
        const d = f.detail;
        const steps = [['발견', d.discovery_year], ['개발 결정', d.fid_year], ['생산 개시', d.start_year]];
        const gap = d.start_year ? d.start_year - d.discovery_year : null;
        return `<ol class="rm-life">${steps.map(([l, y]) => `<li class="${y ? 'is-on' : ''}"><span>${l}</span><b>${y ? `${y}년` : l === '생산 개시' && ['discovered', 'development'].includes(f.stage) ? '생산 전' : '미확인'}</b></li>`).join('')}
            <li class="is-on"><span>상태</span><b>${STAGES[f.stage][0]}</b></li></ol>
            <p class="rm-small rm-dim">${gap == null ? '' : `발견부터 첫 생산까지 ${gap}년. `}출처 상태 표기 ${esc(f.status_raw)} · ${d.status_year ? `${d.status_year}년 확인` : '확인 연도 미상'}</p>
            ${f.stage === 'development' && d.start_year ? `<p class="rm-small">${d.start_year}년에 생산한 이력이 있고, 출처의 현재 상태는 개발 중입니다.</p>` : ''}`;
    };
    const metricTable = (f, kind, title, none) => {
        const ms = f.metrics.filter((m) => m.kind === kind).sort((a, b) => rank(a) - rank(b));
        if (!ms.length) return `<h4>${title}</h4><p class="rm-small">${none}</p>`;
        return `<h4>${title}</h4><table class="rm-metrics"><tbody>${ms.map((m) => {
            const [c, b] = split(m);
            return `<tr><td>${esc(COMMODITY[c] || c)}<br><small class="rm-dim">${kind === 'production' ? '' : `${esc(BASIS[b] || b)} · `}${m.year || '연도 미상'}${m.year ? '년' : ''}</small></td><td>${num(m.value)} ${esc(unit(m.unit))}</td></tr>`;
        }).join('')}</tbody></table>`;
    };
    // The register names the discovery a well belongs to. Distance is never used to link them.
    const wellsOf = (f) => wells.filter((w) => w.discovery && w.discovery === f.label);
    const detail = (f) => {
        const own = f.owners || [];
        const drilled = wellsOf(f);
        return `<section class="rm-study-detail"><button type="button" class="ec-back" data-field-list>← ${STAGES[f.stage][0]} 목록</button>
            <h3>${dot(f.stage)} ${esc(f.label)}</h3>
            <p class="rm-small">전통형 · ${(f.commodities || []).map((c) => COMMODITY[c] || esc(c)).join('·')} · ${f.location.setting === 'offshore' ? '해상' : '육상'}${f.operator ? ` · 운영사 ${esc(f.operator)}` : ''}</p>
            ${timeline(f)}
            ${metricTable(f, 'production', '연간 생산량', f.stage === 'operating' || f.stage === 'ended' ? '생산량을 확보하지 못했습니다(0이 아님).' : '생산을 시작하기 전입니다.')}
            ${metricTable(f, 'reserves', '매장량 · 자원량', '매장량을 확보하지 못했습니다(0이 아님).')}
            ${f.metrics.length ? '<p class="rm-small rm-dim">0은 출처가 적은 값입니다. 생산량과 매장량은 기준 연도가 달라 나눠서 남은 기간을 계산할 수 없습니다. 조건부 자원량은 개발이 확정되지 않아 매장량과 다릅니다.</p>' : ''}
            ${window.ResourceMonitorCCUS?.siteHtml(f.id) || ''}
            ${drilled.length ? `<h4>2026년 시추</h4>${drilled.map((w) => `<button type="button" class="rm-link" data-area-pick="${esc(w.id)}">${esc(w.name)} · ${esc(w.reason)}</button>`).join('')}` : ''}
            ${own.length ? `<details class="rm-refs"><summary>지분 보유 ${own.length}곳</summary>${own.map((o) => `<div class="rm-kv"><span>${esc(o.name)}</span><span>${o.share_pct == null ? '미확인' : `${num(o.share_pct)}%`}</span></div>`).join('')}</details>` : ''}
            <p><button type="button" class="rm-link" data-field-site="${esc(f.id)}">시설 상세 보기 →</button></p></section>`;
    };
    const side = (f) => {
        if (sort === 'oil' || sort === 'gas') { const m = yearly(f, sort); return m ? `${num(m.value)} <small>${m.year}</small>` : f.metrics.some((x) => x.kind === 'production' && split(x)[0] === sort) ? '<small>단위 다름 · 상세</small>' : '<small>미확보</small>'; }
        return `<small>발견</small> ${f.detail.discovery_year}`;
    };
    const median = () => {
        const g = rows.filter((f) => f.detail.start_year && f.detail.discovery_year).map((f) => f.detail.start_year - f.detail.discovery_year).sort((a, b) => a - b);
        const h = g.length >> 1;
        return { n: g.length, years: g.length % 2 ? g[h] : (g[h - 1] + g[h]) / 2 };
    };
    const listHtml = () => {
        const all = list(), m = median();
        const sorts = Object.entries(SORTS).filter(([k]) => ['operating', 'ended'].includes(stage) || !['oil', 'gas'].includes(k));
        return `<p class="rm-small">발견부터 첫 생산까지 걸린 기간의 중앙값은 <b>${m.years}년</b>입니다. 두 연도가 모두 있는 ${m.n}곳을 계산했고, 아직 개발하지 못한 발견지는 빠져 있습니다.</p>
            <div class="rm-study-choices"><label>정렬 <select data-field-sort>${sorts.map(([k, l]) => `<option value="${k}"${k === sort ? ' selected' : ''}>${l}</option>`).join('')}</select></label></div>
            ${['oil', 'gas'].includes(sort) ? `<p class="rm-small rm-dim">${sort === 'oil' ? '원유 백만 Sm³/년' : '가스 십억 Sm³/년'} · 오른쪽 작은 숫자는 실적 연도입니다. 연도가 다른 값도 함께 정렬합니다.</p>` : ''}
            <ol class="rm-rank">${all.slice(0, limit).map((f, i) => `<li><button type="button" class="ec-country" data-field-pick="${esc(f.id)}"><span class="rm-rank-n">${i + 1}</span><span class="ec-name">${esc(f.label)}</span><span class="rm-count">${side(f)}</span></button></li>`).join('')}</ol>
            ${all.length > limit ? `<button type="button" class="ec-filter" data-field-more>더 보기 · ${all.length - limit}곳 남음</button>` : ''}`;
    };
    const panel = () => {
        if (!rows) return '<p class="ec-empty">유·가스전을 불러오는 중…</p>';
        const f = current();
        const count = (s) => rows.filter((r) => r.stage === s).length;
        return `<button type="button" data-area-back class="ec-back">← 자원 모니터</button><h3>노르웨이 전통 유·가스전</h3>
            <div class="rm-stages" role="group" aria-label="사업 단계">
                <button type="button" data-area-open="NOR"><span>탐사 시추</span><b>${wells.length}</b><small>2026년 시추공</small></button>
                ${Object.entries(STAGES).map(([k, [l]]) => `<button type="button" data-field-stage="${k}" aria-pressed="${k === stage}"><span>${dot(k)}${l}</span><b>${count(k)}</b><small>유·가스전</small></button>`).join('')}</div>
            ${f ? detail(f) : listHtml()}
            <p class="rm-small rm-dim">유·가스전 ${rows.length}곳의 유형, 연도, 생산량, 매장량과 위치는 <a href="https://globalenergymonitor.org/projects/global-oil-gas-extraction-tracker" target="_blank" rel="noopener noreferrer">Global Energy Monitor</a> 2026년 3월판(CC BY 4.0)입니다. 탐사 시추와 월별 생산량은 노르웨이 해양청 공개 자료(NLOD)를 가공했습니다. 시추공과 유·가스전은 세는 단위가 달라 더할 수 없습니다.</p>`;
    };
    const layer = (h) => {
        const shown = rows || [];
        return new h.ScatterplotLayer({
            id: 'rm-study-fields', data: shown, pickable: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels', stroked: true,
            getPosition: (f) => [f.location.lon, f.location.lat],
            getRadius: (f) => (f.id === picked ? 10 : f.stage === stage ? 6 : 3.5),
            getFillColor: (f) => [...STAGES[f.stage][1], f.stage === stage || f.id === picked ? 255 : 110],
            getLineColor: [245, 250, 252], getLineWidth: (f) => (f.stage === stage || f.id === picked ? 1.4 : 0),
            updateTriggers: { getRadius: [picked, stage], getFillColor: [picked, stage], getLineWidth: [picked, stage] },
        });
    };
    const change = (t) => { if (!t.matches('[data-field-sort]')) return false; sort = t.value; limit = PAGE; return true; };
    window.ResourceFields = {
        install, ready: () => !!rows, active: () => active, toggle: (v) => { active = v; if (!v) picked = ''; },
        basisLabel: (b) => BASIS[b], bounds, panel, legend, layer, change, current, pick, setStage, more, unpick: () => { picked = ''; },
        tooltip: (f) => `<div class="tooltip-title">${esc(f.label)}</div><div class="tooltip-stat"><span>${STAGES[f.stage][0]}</span><span>발견 ${f.detail.discovery_year}년</span></div>`,
    };
})();
