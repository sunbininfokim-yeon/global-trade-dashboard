// 자원 모니터 › 지역별 확인 자료 (window.ResourceMonitorUpdates)
//
// Data: public/data/resource_monitor/updates/<region>.json, one file per region, written by
// hand-checked research from company reports and official statistics. index.json (from
// scripts/resource_monitor/updates.py) says which file a country is in. The facility files
// stay as their sources published them: this module only lays the checked status, output,
// reserves and power-sector fuel use over them on the page.
//
// Reserves and resources are listed apart and nothing is added up: ore and contained metal,
// a mine and a whole company, and one report year and another are different things.
(() => {
    const DIR = '/public/data/resource_monitor/updates';
    let index = null;
    let pendingIndex = null;
    const files = new Map(); // region -> promise
    const facilities = new Map();
    const plants = new Map();
    const fuel = new Map(); // iso -> rows
    // public/data/mine_facts: found by the daily collector (scripts/mine_facts), confirmed on the original page.
    const FACTS = '/public/data/mine_facts';
    const facts = new Map();
    const factFiles = new Map();
    let factIndex = null;
    const loadFacts = async (iso) => {
        const read = (name) => fetch(`${FACTS}/${name}.json`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`mine_facts ${name} ${r.status}`); return r.json(); });
        factIndex = factIndex || read('index').catch((e) => { console.error('[MineFacts]', e); factIndex = null; return null; });
        if (!(await factIndex)?.countries.includes(iso)) return;
        if (!factFiles.has(iso)) factFiles.set(iso, read(iso).then((d) => { for (const [id, x] of Object.entries(d.facilities)) facts.set(id, x); }).catch((e) => { console.error('[MineFacts]', e); factFiles.delete(iso); }));
        await factFiles.get(iso);
    };

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const fmt = (v) => (Math.abs(v) >= 100 ? Math.round(v).toLocaleString('ko-KR') : Number(v).toLocaleString('ko-KR', { maximumFractionDigits: 3 }));
    const get = (name) => fetch(`${DIR}/${name}.json`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${name} ${r.status}`); return r.json(); });

    const loadIndex = () => {
        pendingIndex = pendingIndex || get('index').then((d) => { index = d; }).catch((e) => { console.error('[ResourceUpdates]', e); pendingIndex = null; });
        return pendingIndex;
    };
    const regionOf = (iso) => Object.keys(index?.regions || {}).find((r) => index.regions[r].includes(iso));
    /** Never rejects: without this file the page still shows the published facility data. */
    const loadRegion = async (iso) => {
        await loadIndex();
        const region = regionOf(iso);
        if (!region) return;
        if (!files.has(region)) {
            files.set(region, get(region).then((d) => {
                for (const x of d.facilities) facilities.set(x.id, x);
                for (const x of d.power_plants) plants.set(x.id, x);
                for (const x of d.power_fuel) fuel.set(x.iso3, [...(fuel.get(x.iso3) || []), x]);
            }).catch((e) => { console.error('[ResourceUpdates]', e); files.delete(region); }));
        }
        await files.get(region);
    };
    const load = (iso) => Promise.all([loadRegion(iso), loadFacts(iso)]);
    /** Lay the checked status over the published records of one country. */
    const apply = (rows) => (rows || []).map((f) => {
        const u = facilities.get(f.id);
        const x = facts.get(f.id);
        const g = x ? { ...f, facts: x } : f;
        return u ? { ...g, status: u.status, published_status: f.status, update: u } : g;
    });
    /** Mines of one owner with the very same figure for a year: the source spread a total over them.
        `${year}|${value}` -> how many mines carry it. */
    const splitOf = (f, rows) => {
        const out = new Map();
        if (f.facility_type !== 'ore_mine') return out;
        const own = (x) => x.owners?.[0]?.name;
        const mates = (rows || []).filter((x) => x.id !== f.id && x.facility_type === 'ore_mine' && (own(f) && own(x) === own(f) || x.name.split(' ')[0] === f.name.split(' ')[0]));
        for (const m of f.metrics || []) {
            if (m.kind !== 'production' || !m.value) continue;
            const n = mates.filter((x) => (x.metrics || []).some((y) => y.kind === 'production' && y.year === m.year && y.value === m.value && y.unit === m.unit)).length;
            if (n) out.set(`${m.year}|${m.value}`, n + 1);
        }
        return out;
    };

    const STATUS = { operating: '가동', development: '개발 중', shut_in: '중단', closed: '폐쇄' };
    const GOODS = {
        copper: '구리', nickel: '니켈', cobalt: '코발트', lithium: '리튬', aluminum: '알루미늄', alumina: '알루미나', bauxite: '보크사이트', zinc: '아연', lead: '납',
        tin: '주석', gold: '금', silver: '은', platinum: '백금', palladium: '팔라듐', molybdenum: '몰리브덴', chromium: '크롬', manganese: '망간', iron_ore: '철광석',
        coal: '석탄', uranium: '우라늄', rare_earths: '희토류', gold_equivalent: '금 환산', lithium_carbonate: '탄산리튬', copper_ore: '구리 광석', copper_concentrate: '구리 정광',
        'copper ore': '구리 광석', 'copper concentrate': '구리 정광', 'zinc-lead ore': '아연·납 광석', 'copper-nickel ore': '구리·니켈 광석',
        'rare earth oxides': '희토류 산화물', 'NdPr oxide': '네오디뮴·프라세오디뮴 산화물', electricity: '전력',
        pgm: '백금족 합계(PGM)', spodumene_concentrate: '스포듀민 정광(리튬 원료)', nepheline: '네펠린 광석',
    };
    const SCOPE = { mine: '광산 단위', operator: '회사 전체', project: '사업장·단지 전체', plant: '발전소 단위' };
    const CATEGORY = {
        proven: '확정(proven)', probable: '추정(probable)', proven_probable: '확정+추정(proven+probable)', unspecified: '구분 미기재(합계)', measured: '정측(measured)', indicated: '개산(indicated)', inferred: '예상(inferred)',
        measured_indicated: '정측+개산(measured+indicated)', measured_indicated_inferred: '정측+개산+예상', indicated_inferred: '개산+예상(indicated+inferred)', recoverable: '가채', in_place: '부존', unspecified: '구분 미상',
    };
    const UNIT = {
        'thousand tonnes': '천 톤', 'million m3': '백만 m³', tonne: '톤', t: '톤', kt: '천 톤', Mt: '백만 톤', thousand_m3: '천 m³', kilolitre: 'kL', thousand_barrels: '천 배럴',
        MMSCF: '백만 ft³', koz: '천 온스', oz: '온스', 'thousand oz': '천 온스', 'million oz': '백만 온스', 'million lb': '백만 파운드', 'thousand lb': '천 파운드',
        'billion lb': '십억 파운드', 'thousand short tons': '천 쇼트톤', 'million short tons': '백만 쇼트톤', 'short tons': '쇼트톤', 'million long tons': '백만 롱톤', 'kt Li2O': '천 톤(Li₂O)', 'Mt Li2O': '백만 톤(Li₂O)', dmt: '건조 톤', Moz: '백만 온스', 'million kWh': '백만 kWh', 't (wet)': '톤(습윤)', 't (dry)': '톤(건조)', 't (dry, SC6)': '톤(건조, SC6 환산)', 'thousand barrels per day': '천 배럴/일',
        'billion cubic metres': '십억 m³', '1000 metric tons': '천 톤',
    };
    const good = (c) => esc(GOODS[c] || c);
    const unit = (u) => esc(UNIT[u] || u);
    const link = (s) => (s?.url ? `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.publisher || s.title)}</a>` : esc(s?.publisher || s?.title || ''));
    // Attributable tonnage is one company's cut of a mine, not what the mine produced.
    const share = (m) => (/지분 [\d.]+% 몫|지분[^.]*몫|Rio Tinto 몫|귀속분이라고/.test(m.basis) ? '<br><span class="rm-warn">이 회사의 몫만 적은 값(시설 전체 아님)</span>' : '');
    const period = (m) => `${esc(m.year)}${m.reporting_period ? `<br><span class="rm-dim">${esc(m.reporting_period)}</span>` : ''}`;

    const statusHtml = (u) => `${STATUS[u.status] || esc(u.status)} <span class="rm-dim">(${esc(u.status_as_of)} 기준 · ${link(u.status_source || u.source)})</span>`;
    const outputHtml = (u) => {
        const rows = [...(u.production || [])].sort((a, b) => b.year - a.year);
        if (!rows.length) return '';
        const table = (list) => `<table class="rm-metrics"><thead><tr><th>연도</th><th>값</th><th>정의(출처 원문)</th></tr></thead><tbody>${list.map((m) => `<tr><td>${period(m)}</td>
            <td class="rm-num">${fmt(m.value)} <em>${unit(m.unit)}</em><br><span class="rm-dim">${good(m.commodity)}</span></td>
            <td>${esc(m.basis)} <span class="${m.scope === 'operator' ? 'rm-warn' : 'rm-dim'}">(${esc(SCOPE[m.scope] || m.scope)})</span>${share(m)}${m.source ? ` · ${link(m.source)}` : ''}</td></tr>`).join('')}</tbody></table>`;
        // Latest figure of each product first; earlier years fold away.
        const latest = new Map();
        for (const m of rows) { const k = `${m.commodity}|${m.unit}|${m.basis}|${m.scope}`; if (!latest.has(k)) latest.set(k, m); }
        const head = rows.filter((m) => [...latest.values()].includes(m) && m.year === Math.max(...rows.filter((x) => x.commodity === m.commodity).map((x) => x.year)));
        const older = rows.filter((m) => !head.includes(m));
        return `${table(head)}${older.length ? `<details class="rm-table"><summary>이전 연도 보기 (${older.length})</summary>${table(older)}</details>` : ''}`;
    };
    const stockTable = (rows, u) => `<table class="rm-metrics"><thead><tr><th>기준일</th><th>값</th><th>구분</th></tr></thead><tbody>${rows.map((m) => `<tr><td>${esc(m.as_of)}</td>
        <td class="rm-num">${fmt(m.value)} <em>${unit(m.unit)}</em><br><span class="rm-dim">${good(m.commodity)} ${m.quantity === 'ore' ? '광석량' : '금속 함유량'}</span></td>
        <td>${esc(CATEGORY[m.category] || m.category)} · ${esc(m.standard)}${m.grade != null && m.grade !== '' ? `<br>품위 ${esc(typeof m.grade === 'object' ? Object.values(m.grade).join(' ') : m.grade)}` : ''}<br><span class="rm-dim">${esc(m.basis)} (${esc(SCOPE[m.scope] || m.scope)})</span>${share(m)}${m.source && m.source.url !== u.source?.url ? ` · ${link(m.source)}` : ''}</td></tr>`).join('')}</tbody></table>`;
    const stockHtml = (u) => {
        const all = u.reserves || [];
        const part = (kind, title) => {
            const rows = all.filter((m) => m.kind === kind);
            return rows.length ? `<h4>${title} <span class="rm-tag rm-tag-fac">회사 보고</span></h4>${stockTable(rows, u)}` : '';
        };
        return all.length ? `${part('reserves', '매장량')}${part('resources', '자원량')}
            <p class="rm-small rm-dim">매장량은 캐낼 수 있다고 확인한 양, 자원량은 땅속에 있다고 보는 양입니다. 자원량에 매장량이 포함되기도 해 더하지 않습니다. 광석량과 금속 함유량도 다른 값입니다.</p>` : '';
    };
    const noteHtml = (u) => (typeof u.note === 'string' && u.note ? `<p class="rm-small rm-dim">${esc(u.note)}</p>` : '');
    /** Checked output and reserves of one mine, smelter or power plant. */
    const facilityHtml = (u) => {
        const out = outputHtml(u);
        const stock = stockHtml(u);
        if (!out && !stock && !u.note) return '';
        return `<section class="rm-update">${out ? `<h4>최근 실적 <span class="rm-tag rm-tag-fac">회사·정부 보고</span></h4>${out}
            <p class="rm-small rm-dim">값과 단위는 출처 그대로입니다. "회사 전체" 값은 이 시설만의 생산량이 아닙니다.</p>` : ''}${stock}${noteHtml(u)}
            <p class="rm-small rm-src">출처: ${link(u.source)} · ${esc(u.source?.title)}${u.source?.date ? ` · ${esc(u.source.date)}` : ''}</p></section>`;
    };

    /** Output and reserves the daily collector confirmed on the original page, where the checked file has none. */
    const factsHtml = (f) => {
        const x = f.facts;
        if (!x) return '';
        const u = { production: f.update?.production?.length ? [] : x.production || [], reserves: f.update?.reserves?.length ? [] : x.reserves || [] };
        const out = outputHtml(u);
        const stock = stockHtml(u);
        return out || stock ? `<section class="rm-update">${out ? `<h4>최근 실적 <span class="rm-tag rm-tag-fac">회사·정부 보고</span></h4>${out}` : ''}${stock}
            <p class="rm-small rm-dim">${x.basis === 'msha' && !stock ? '정부 신고 자료를 광산 이름과 좌표로 맞춘 값입니다.' : '원문을 열어 숫자와 광산 이름을 확인한 값입니다.'} 값과 단위는 출처 그대로입니다.</p></section>` : '';
    };
    /** What to say where a figure is missing: whether anyone has looked, and when. */
    const triedKo = (f, kind) => {
        const c = f.facts?.checked?.[kind];
        if (!c || c.state === 'found') return '';
        return c.state === 'unverified' ? ` ${esc(c.date)}에 찾아봤지만 원문에서 확인되지 않아 싣지 않았습니다(${esc(c.reason)}).` : ` ${esc(c.date)}에 찾아봤지만 공개된 값을 찾지 못했습니다.`;
    };
    /** Companies holding the well licences of a field, most wells first. Not who owns the field. */
    const wellOperatorsHtml = (f) => {
        const x = f.facts;
        if (!x?.operators) return '';
        const rest = x.operators_total - x.operators.length;
        return `${x.operators.map(([name, n]) => `${esc(name)} <span class="rm-dim">유정 ${fmt(n)}개</span>`).join('<br>')}${rest > 0 ? `<br><span class="rm-dim">외 ${fmt(rest)}개 회사</span>` : ''}
            <br><span class="rm-dim">유정 면허를 가진 회사이며, 유전 전체의 소유주는 아닙니다. 폐정과 계획 유정은 뺐습니다(모두 ${fmt(x.wells)}개). ${esc(x.operators_as_of)} 확인 · ${link(x.operators_source)}<br>이 사이트가 공개 자료를 직접 센 값이며, 해당 기관의 공식 집계가 아니고 기관이 보증하지도 않습니다. ${esc(x.operators_source.licence || '')}</span>`;
    };
    const factOwner = (f) => (f.facts?.owners ? { owners: f.facts.owners, operator: f.facts.operator, as_of: f.facts.owners_as_of, source: f.facts.owners_source, note: f.facts.owners_note, basis: 'report' } : null);

    // ---- fuel burned for power, by country ------------------------------
    const FUEL = { coal: '석탄', gas: '가스', oil: '석유' };
    const plain = (s) => String(s || '').replace(/ · (잠정치\(p\)|출처 추정치\(e\)).*$/, '').replace(/\(발전소 주사업.*$/, '');
    // EIA totals cover every use, so they never appear under the power heading.
    const everyUse = (x) => x.coverage.startsWith('국가 전체 소비');
    const nationalHtml = (iso, key) => {
        const x = (fuel.get(iso) || []).filter((y) => y.fuel === key && everyUse(y)).sort((a, b) => String(b.period).localeCompare(String(a.period)))[0];
        return x ? `<b>${fmt(x.value)} ${unit(x.unit)}</b> <span class="rm-dim">${esc(x.period)}년 · ${link(x.source)}</span>${/추정/.test(x.coverage) ? '<br><span class="rm-dim">출처의 추정이 섞였을 수 있음</span>' : ''}` : '';
    };
    const fuelHtml = (iso, key) => {
        const rows = (fuel.get(iso) || []).filter((x) => x.fuel === key && !everyUse(x));
        const groups = new Map();
        for (const x of rows) { const k = `${plain(x.coverage)}|${x.unit}`; groups.set(k, [...(groups.get(k) || []), x]); }
        return [...groups.values()].map((list) => {
            const s = list.slice().sort((a, b) => String(b.period).localeCompare(String(a.period)));
            const flag = (x) => (/추정/.test(x.coverage) ? ' <span class="rm-est">추정</span>' : /잠정/.test(x.coverage) ? ' <span class="rm-dim">잠정</span>' : '');
            const show = (x) => `${fmt(x.value)} ${unit(x.unit)}${flag(x)}`;
            return `<div class="rm-nat"><div class="rm-nat-head"><span>발전용 ${FUEL[key]}</span><span class="rm-nat-v">${show(s[0])} <small>${esc(s[0].period)}</small></span></div>
                <div class="rm-small rm-dim">범위: ${esc(plain(s[0].coverage))}</div>
                ${s.length > 1 ? `<details class="rm-table"><summary>기간별 보기 (${s.length})</summary><div class="rm-table-box"><table class="rm-metrics"><tbody>${s.map((x) => `<tr><td>${esc(x.period)}</td><td class="rm-num">${show(x)}</td></tr>`).join('')}</tbody></table></div></details>` : ''}
                <div class="rm-small rm-dim">출처 ${link(s[0].source)}</div></div>`;
        }).join('');
    };

    window.ResourceMonitorUpdates = {
        load, apply, statusHtml, facilityHtml, fuelHtml, nationalHtml, STATUS, plant: (id) => plants.get(id) || null,
        factsHtml, wellOperatorsHtml, triedKo, factOwner, splitOf,
        hasOutput: (f) => !!(f.update?.production?.length || f.facts?.production?.length), hasStock: (f) => !!(f.update?.reserves?.length || f.facts?.reserves?.length),
    };
})();
