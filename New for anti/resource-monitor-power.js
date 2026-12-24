// 자원 모니터 › 소비 탭: 화력발전소 (window.ResourceMonitorPower)
//
// Data: public/data/power_plants/ (scripts/power_plants/build_power_plants.py, from
// GEM GCPT/GOGPT). index.json + countries/<ISO3>.json, read when the tab opens and
// kept apart from the facility files.
//
// Capacity (MW) is what a unit can deliver. It is never shown as fuel use or as
// generation, and no fuel use is estimated from it.
(() => {
    const DIR = '/public/data/power_plants';
    const CAT = {
        coal: { ko: '석탄', color: [148, 163, 184] }, gas: { ko: '가스', color: [56, 189, 248] }, oil: { ko: '석유', color: [251, 191, 36] },
        multi: { ko: '여러 연료 겸용', color: [192, 132, 252] }, byproduct: { ko: '제철 부생가스', color: [244, 114, 182] },
        other: { ko: '기타(세부 미상)', color: [203, 213, 225] },
    };
    const STATUS = { operating: '가동', construction: '건설 중' };
    const BUILD = [74, 222, 128];
    const REVIEW = [251, 146, 60];
    const TECH = {
        subcritical: '아임계', supercritical: '초임계', 'ultra-supercritical': '초초임계', IGCC: '석탄가스화 복합', 'combined cycle': '복합화력',
        'gas turbine': '가스터빈', 'steam turbine': '증기터빈', 'internal combustion': '내연기관', ICCC: '내연 복합', ISCC: '태양열 통합 복합', AFC: '앨럼 사이클',
    };
    const FUEL = {
        'natural gas': '천연가스', LNG: 'LNG', 'coalbed methane': '석탄층가스', 'waste heat from natural gas': '천연가스 폐열', 'gaseous propane': '프로판가스',
        'fuel oil': '연료유', 'heavy fuel oil': '중유', 'light fuel oil': '경질유', diesel: '경유', 'crude oil': '원유', kerosene: '등유', naphtha: '나프타',
        'petroleum coke': '석유코크스', 'jet fuel': '항공유', 'liquefied petroleum gas': 'LPG', gasoline: '휘발유', 'waste/other oil': '폐유·기타 석유',
        'blast furnace gas': '고로가스', 'coke oven gas': '코크스로가스', bituminous: '역청탄', subbituminous: '아역청탄', lignite: '갈탄', anthracite: '무연탄',
        'waste coal': '폐석탄', 'hydrogen (unknown)': '수소', 'hydrogen (green)': '수소(그린)',
    };
    const FAMILY = { 'fossil gas': '가스', 'fossil liquids': '석유', coal: '석탄', bioenergy: '바이오', 'industrial by-product': '산업 부생가스', other: '기타' };
    const SOURCE = { domestic: '국내', imported: '수입', 'domestic/imported': '국내·수입' };
    const CAPTIVE = {
        chemicals: '화학', 'iron & steel': '철강', 'oil & refining': '석유·정유', aluminum: '알루미늄', 'pulp & paper': '제지', nickel: '니켈',
        'other metals & mining': '기타 금속·광업', 'data center': '데이터센터', 'industrial park': '산업단지', 'cement & building': '시멘트·건자재',
        'coal mining & coal products': '석탄 채굴·가공', agriculture: '농업', machinery: '기계', automobiles: '자동차', textiles: '섬유', sugar: '제당',
        rubber: '고무', electronics: '전자', nutrition: '식품', cryptocurrency: '암호화폐', dairy: '낙농', other: '기타',
    };

    let index = null;
    let pending = null;
    const lists = new Map(); // iso -> plants, or null after a failure
    const st = { status: null, cat: null };

    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const mw = (n) => `${Number(n).toLocaleString('ko-KR', { maximumFractionDigits: 1 })} MW`;
    const num = (n) => n.toLocaleString('ko-KR');
    const get = (p) => fetch(`${DIR}/${p}`, { cache: 'no-cache' }).then((r) => { if (!r.ok) throw new Error(`${p} ${r.status}`); return r.json(); });

    const loadIndex = () => {
        pending = pending || get('index.json').then((d) => { index = d; return d; })
            .catch((e) => { console.error('[PowerPlants]', e); pending = null; return null; });
        return pending;
    };
    const loadCountry = async (iso) => {
        if (lists.get(iso)) return;
        lists.delete(iso);
        const ix = await loadIndex();
        if (!ix) { lists.set(iso, null); return; }
        if (!ix.countries[iso]) { lists.set(iso, []); return; }
        lists.set(iso, await get(`countries/${iso}.json`).catch((e) => { console.error('[PowerPlants]', e); return null; }));
    };

    // ---- which units belong to a commodity ------------------------------
    const applies = (commodity) => ['coal', 'oil_gas', 'oil', 'gas'].includes(commodity);
    const fits = (u, commodity) => {
        if (commodity === 'coal') return u.category === 'coal';
        if (commodity === 'oil_gas') return u.category !== 'coal';
        return u.category === commodity || (u.category === 'multi' && (u.families || []).includes(commodity));
    };
    const pick = (p, commodity, skip) => p.units.filter((u) => fits(u, commodity)
        && (skip === 'status' || !st.status || u.status === st.status) && (skip === 'cat' || !st.cat || u.category === st.cat));
    const sum = (units) => Math.round(units.reduce((a, u) => a + u.mw, 0) * 10) / 10;
    const plantsFor = (iso, commodity) => (lists.get(iso) || []).map((p) => ({ p, units: pick(p, commodity) })).filter((x) => x.units.length);
    const mainCat = (units) => {
        const by = {};
        for (const u of units) by[u.category] = (by[u.category] || 0) + u.mw;
        return Object.keys(by).sort((a, b) => by[b] - by[a])[0];
    };
    const find = (iso, id) => (lists.get(iso) || []).find((p) => p.id === id) || null;
    const reset = () => { st.status = null; st.cat = null; };
    const setFilter = (key, value) => { st[key] = value || null; };

    // ---- map ------------------------------------------------------------
    // Hovering redraws the layer, so the same points are reused until the choice changes.
    let drawn = { key: null, data: [] };
    const pointsFor = (iso, commodity) => {
        const key = [iso, commodity, st.status, st.cat, !!lists.get(iso)].join('|');
        if (drawn.key !== key) {
            drawn = { key, data: plantsFor(iso, commodity)
                .map((x) => ({ ...x, mw: sum(x.units), cat: mainCat(x.units), build: x.units.some((u) => u.status === 'construction') }))
                .sort((a, b) => b.mw - a.mw) };
        }
        return drawn.data;
    };
    const layers = (h, { iso, commodity, id, hover }) => {
        const data = pointsFor(iso, commodity);
        const scale = data.length > 300 ? 0.55 : 1;
        return [new h.ScatterplotLayer({
            id: 'resource-monitor-power', data, pickable: true, stroked: true, filled: true, radiusUnits: 'pixels', lineWidthUnits: 'pixels',
            getPosition: (d) => [d.p.lon, d.p.lat],
            getRadius: (d) => scale * (2.5 + 8 * Math.sqrt(Math.min(d.mw, 6000) / 6000)) + (d.p.id === id ? 3 : d.p.id === hover ? 2 : 0),
            // Hollow = approximate position, as for the facilities.
            getFillColor: (d) => [...CAT[d.cat].color, d.p.accuracy === 'exact' ? 190 : 40],
            getLineColor: (d) => (d.p.id === id ? [255, 255, 255, 255] : d.p.geo_check === 'mismatch' ? [...REVIEW, 255] : d.build ? [...BUILD, 255] : [...CAT[d.cat].color, 255]),
            getLineWidth: (d) => (d.p.id === id ? 2.5 : d.p.geo_check === 'mismatch' || d.build ? 1 + scale : 1),
            updateTriggers: { getRadius: [id, hover], getLineColor: [id], getLineWidth: [id] },
        })];
    };
    const plantOf = (info) => (info?.layer?.id === 'resource-monitor-power' ? info.object?.p || null : null);
    const bySta = (units) => Object.keys(STATUS).map((s) => [s, sum(units.filter((u) => u.status === s))]).filter(([, v]) => v > 0);
    const tooltip = (info) => `<div class="tooltip-title">${esc(info.object.p.name)}</div>
        ${bySta(info.object.units).map(([s, v]) => `<div class="tooltip-stat"><span>${CAT[info.object.cat].ko} · ${STATUS[s]} 설비 용량</span><span>${mw(v)}</span></div>`).join('')}`;
    const legendHtml = (iso, commodity) => {
        const rows = plantsFor(iso, commodity);
        const cats = Object.keys(CAT).filter((c) => rows.some((x) => mainCat(x.units) === c));
        return `<div class="rm-leg"><b>화력발전소</b>
            ${cats.map((c) => `<span><i class="rm-dot" style="--c:rgb(${CAT[c].color.join(',')})"></i>${CAT[c].ko}</span>`).join('')}
            <span>점 크기 = 설비 용량(소비량 아님)</span>
            <span><i class="rm-dot rm-dot-hollow"></i>속 빈 점 = 근사 위치</span>
            ${rows.some((x) => x.units.some((u) => u.status === 'construction')) ? '<span><i class="rm-dot rm-dot-build"></i>초록 테두리 = 건설 중 설비 포함</span>' : ''}
            ${rows.some((x) => x.p.geo_check === 'mismatch') ? '<span><i class="rm-dot rm-dot-review"></i>주황 테두리 = 위치 검토 필요</span>' : ''}</div>`;
    };

    // ---- text -----------------------------------------------------------
    const fuelKo = (raw) => (raw || '').split(', ').filter(Boolean).map((part) => {
        const [head, tail = ''] = part.split(': ');
        const [, name, share] = tail.match(/^(.*?)(?:\s*\[([\d.]+%)\])?$/) || [];
        const ko = FUEL[name] || (['unknown', 'other', ''].includes(name) ? `${FAMILY[head] || head}(세부 미상)` : name);
        return share ? `${ko} ${share}` : ko;
    }).join(', ');
    const techKo = (raw) => (raw ? raw.split('/').map((x) => TECH[x] || x).join('/') : '');
    const coalKo = (raw) => (raw ? (raw.startsWith('unknown') ? '탄종 미상' : FUEL[raw.replace(' with CCS', '')] || raw) + (raw.includes('CCS') ? ' (CCS)' : '') : '');
    const captiveKo = (raw) => raw.split(', ').map((x) => CAPTIVE[x] || x).join(', ');
    const LIMIT = { coal: '30MW 미만 석탄 설비', other: '50MW 미만(EU·영국은 20MW 미만) 석유·가스 설비' };
    const limitOf = (commodity) => (commodity === 'coal' ? LIMIT.coal : LIMIT.other);
    const NOTE = '<p class="rm-status rm-power-note"><b>설비 용량(MW)은 연료 소비량이 아닙니다.</b> 발전소가 낼 수 있는 최대 출력이며 실제 발전량과도 다릅니다. 발전소별 연료 소비량은 확보하지 못했습니다(0이 아님). 용량으로 추정하지 않습니다.</p>';
    const cites = (keys) => `<details class="rm-sources"><summary>발전소 출처·라이선스</summary><ul class="rm-cites">${keys.map((k) => index?.sources[k]).filter(Boolean).map((s) => `<li><a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.dataset)}</a> · ${esc(s.release)} · ${esc(s.license)}<br><span class="rm-dim">${esc(s.citation)} 대상: ${esc(s.scope)}. 가동·건설 중 설비만 골라 실었습니다.</span></li>`).join('')}</ul></details>`;
    const keysFor = (commodity) => [commodity === 'coal' ? 'gcpt' : 'gogpt'];

    const chips = (label, key, active, items) => (items.length < 2 && !active ? '' : `<div class="ec-filters rm-types" role="group" aria-label="${label}"><span class="rm-chip-l">${label}</span>
        <button type="button" class="ec-filter${!active ? ' is-on' : ''}" data-rm-power-${key}="">전체</button>
        ${items.map(([k, ko, n]) => `<button type="button" class="ec-filter${active === k ? ' is-on' : ''}" data-rm-power-${key}="${k}" aria-pressed="${active === k}">${ko}<span>${num(n)}</span></button>`).join('')}</div>`);

    const rowHtml = ({ p, units }) => {
        const c = mainCat(units);
        return `<li><button type="button" class="rm-fac" data-rm-power="${esc(p.id)}"><span class="rm-dot" style="--c:rgb(${CAT[c].color.join(',')})"></span>
            <span class="rm-fac-main"><span class="rm-fac-name">${esc(p.name)}</span>
            <span class="rm-fac-sub">${[...new Set(units.map((u) => CAT[u.category].ko))].join('·')} · ${bySta(units).map(([s, v]) => `${STATUS[s]} ${mw(v)}`).join(' · ')}</span></span>
            ${p.geo_check === 'mismatch' ? '<span class="rm-badge rm-badge-review">위치 검토</span>' : ''}</button></li>`;
    };

    const summaryHtml = (iso, commodity) => {
        const units = (lists.get(iso) || []).flatMap((p) => p.units.filter((u) => fits(u, commodity)));
        const cell = (c, s) => {
            const own = units.filter((u) => u.category === c && u.status === s);
            return own.length ? `${mw(sum(own))}<br><span class="rm-dim">설비 ${num(own.length)}건</span>` : '<span class="rm-dim">목록에 없음</span>';
        };
        const cats = Object.keys(CAT).filter((c) => units.some((u) => u.category === c));
        return `<h4>화력발전 설비 용량 <span class="rm-tag rm-tag-fac">발전소 목록 합계</span></h4>
            <table class="rm-metrics"><thead><tr><th>연료</th><th>가동</th><th>건설 중</th></tr></thead><tbody>
            ${cats.map((c) => `<tr><td>${CAT[c].ko}</td><td class="rm-num">${cell(c, 'operating')}</td><td class="rm-num">${cell(c, 'construction')}</td></tr>`).join('')}</tbody></table>
            <p class="rm-small rm-dim">${limitOf(commodity)}는 출처에 없어 국가 전체 용량보다 작을 수 있습니다. 한 건은 터빈 한 대일 수도, 단지 한 단계일 수도 있습니다.${cats.includes('multi') ? ' 겸용 설비가 어떤 연료를 얼마나 쓰는지는 출처에 없어 따로 적었습니다.' : ''}</p>`;
    };

    const countryHtml = (iso, commodity, { limit }) => {
        const all = lists.get(iso);
        if (all === undefined) return `${NOTE}<p class="ec-empty">발전소 목록을 불러오는 중…<span class="inline-spinner" aria-hidden="true"></span></p>`;
        if (all === null) return `${NOTE}<p class="ec-empty">발전소 목록을 불러오지 못했습니다. <button type="button" class="ec-filter" data-rm-tab="power">다시 시도</button></p>`;
        if (!all.some((p) => p.units.some((u) => fits(u, commodity)))) {
            return `${NOTE}<p class="rm-small rm-dim">가동하거나 건설 중인 설비가 이 목록에 없습니다. ${limitOf(commodity)}는 출처의 대상이 아니므로 발전소가 없다는 뜻은 아닙니다.</p>${cites(keysFor(commodity))}`;
        }
        const count = (key, k) => all.filter((p) => pick(p, commodity, key).some((u) => (key === 'status' ? u.status : u.category) === k)).length;
        const facet = (key, map) => Object.keys(map).map((k) => [k, map[k].ko || map[k], count(key, k)]).filter(([k, , n]) => n || st[key] === k);
        const rows = plantsFor(iso, commodity).sort((a, b) => sum(b.units) - sum(a.units) || a.p.name.localeCompare(b.p.name));
        return `${NOTE}<section class="rm-sec">${summaryHtml(iso, commodity)}
            <h4>발전소 ${num(rows.length)}곳 <span class="rm-tag rm-tag-fac">개별 시설</span></h4>
            ${chips('상태', 'status', st.status, facet('status', STATUS))}
            ${commodity === 'coal' ? '' : chips('연료', 'cat', st.cat, facet('cat', CAT))}
            ${rows.length ? '' : '<p class="rm-small rm-dim">조건에 맞는 발전소가 없습니다.</p>'}
            <ul class="rm-facs">${rows.slice(0, limit).map(rowHtml).join('')}</ul>
            ${rows.length > limit ? `<button type="button" class="rm-more" data-rm-more>더 보기 (${num(rows.length - limit)}곳 남음)</button>` : ''}</section>${cites(keysFor(commodity))}`;
    };

    const kv = (k, v) => (v ? `<div class="rm-kv"><span>${k}</span><span>${v}</span></div>` : '');
    const people = (raw, imputed) => (raw ? raw.split('; ').map((x) => esc(x).replace(/^unknown\b/, '미상').replace(/\[([\d.]+)%\]/, (_, n) => `<b>${Number(n)}%</b>`)).join('<br>') + (imputed ? '<br><span class="rm-dim">지분율은 출처의 추정이라 싣지 않음</span>' : '') : '');
    const detailHtml = (p, nameOf) => {
        const key = p.id.split(':')[0];
        const src = index?.sources[key];
        const of = (u, k) => u[k] ?? p[k];
        const fuelOf = (u) => (key === 'gcpt' ? coalKo(of(u, 'coal_type')) || '탄종 미상' : fuelKo(of(u, 'fuel')));
        const varies = (k) => p.units.some((u) => u[k]) && !p[k];
        const ownersVary = varies('owner');
        const groups = new Map();
        for (const u of p.units) { const k = `${u.category}|${u.status}`; groups.set(k, [...(groups.get(k) || []), u]); }
        return `<div class="rm-detail">
            <p class="rm-type"><span class="rm-dot" style="--c:rgb(${CAT[mainCat(p.units)].color.join(',')})"></span>화력발전소 · ${[...new Set(p.units.map((u) => CAT[u.category].ko))].join(', ')}</p>
            <h3>${esc(p.name)}</h3>
            <h4>설비 용량 <span class="rm-tag rm-tag-fac">이 시설만</span></h4>
            ${[...groups].map(([k, us]) => { const [c, s] = k.split('|'); return kv(`${CAT[c].ko} · ${STATUS[s]}`, `<b>${mw(sum(us))}</b> <span class="rm-dim">설비 ${us.length}건</span>`); }).join('')}
            ${NOTE}
            ${kv('현지명', esc(p.name_local))}
            ${kv('행정구역', [p.region, p.place].filter(Boolean).map(esc).join(' · '))}
            ${kv('위치', `${p.lat.toFixed(3)}, ${p.lon.toFixed(3)} · ${p.accuracy === 'exact' ? '정확' : '근사(대표점)'}${p.points ? `<br><span class="rm-dim">출처에 설비별 좌표가 ${p.points}개 있어 용량이 가장 큰 설비의 좌표를 썼습니다.</span>` : ''}`)}
            ${p.geo_check === 'mismatch' ? kv('위치 검토', '<span class="rm-review-t">출처의 국가와 지도 경계가 맞지 않습니다. 국가와 좌표 모두 출처 원값입니다.</span>') : ''}
            ${kv('운영사', esc(p.operator))}
            ${kv('소유주', people(p.owner, p.owner_imputed) || (ownersVary ? '설비마다 다름(아래 표)' : '<span class="rm-dim">출처에 없음</span>'))}
            ${kv('모회사', people(p.parent, p.parent_imputed))}
            ${src ? `<p class="rm-small rm-dim">소유 관계는 ${esc(src.dataset)} ${esc(src.release)} 자료 기준입니다.</p>` : ''}
            ${kv('연료', varies('fuel') || varies('coal_type') ? '설비마다 다름(아래 표)' : esc(fuelOf(p.units[0])))}
            ${key === 'gcpt' ? kv('석탄 조달', SOURCE[p.coal_source] || (varies('coal_source') ? '설비마다 다름' : '<span class="rm-dim">출처에 없음</span>')) : ''}
            ${kv('함께 때는 연료', p.alt_fuel ? p.alt_fuel.split(', ').map((x) => FAMILY[x] || esc(x)).join(', ') : '')}
            ${kv('자가발전', p.captive ? `${esc(captiveKo(p.captive))} <span class="rm-dim">시설용</span>` : '')}
            <h4>설비별</h4>
            <div class="rm-power-units"><table class="rm-metrics"><thead><tr><th>설비</th><th>용량</th><th>상태·시기</th></tr></thead><tbody>
            ${p.units.map((u) => `<tr><td>${esc(u.name || u.id)}</td><td class="rm-num">${mw(u.mw)}</td><td>${STATUS[u.status]}${u.year ? ` · ${u.status === 'construction' ? `${u.year}년 가동 예정` : `${u.year}년 가동`}` : ' · 가동 연도 미상'}${u.retire ? `<br>${u.retire}년 폐쇄 예정` : ''}
                <br><span class="rm-dim">${[fuelOf(u), techKo(of(u, 'tech')), u.chp ? '열병합' : ''].filter(Boolean).map(esc).join(' · ')}${ownersVary && u.owner ? `<br>소유 ${people(u.owner, of(u, 'owner_imputed'))}` : ''}</span></td></tr>`).join('')}</tbody></table></div>
            <p class="rm-small rm-dim">폐쇄·중단·계획 설비는 싣지 않았습니다.</p>
            <p class="rm-small rm-src">출처: ${src ? `<a href="${esc(src.url)}" target="_blank" rel="noopener">${esc(src.dataset)}</a> · ${esc(src.release)} · ${esc(src.license)} · <a href="${esc((index.wiki || '') + p.wiki)}" target="_blank" rel="noopener">시설 설명</a><br><span class="rm-dim">${esc(src.citation)}</span>` : ''}<br><span class="rm-dim">ID ${esc(p.id)}</span></p></div>`;
    };

    window.ResourceMonitorPower = { applies, loadCountry, find, reset, setFilter, layers, plantOf, tooltip, legendHtml, countryHtml, detailHtml, _summary: (iso) => lists.get(iso) };
})();
