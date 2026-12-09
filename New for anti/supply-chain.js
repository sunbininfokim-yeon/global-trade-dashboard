// 공급망 — 고객사 · 선택 기업 · 1차 공급사 · 2차 공급사 (kfa_pecr/supply_v1.json, tools/ops/build_kfa_supply.py)
// 각 회사가 사업보고서 '사업의 내용'에 밝힌 주요 매출처·매입처만 잇는다. 한 쪽만 밝혀도 관계가 생긴다:
//   A 의 매입처에 B → B 가 A 의 공급사,  A 의 매출처에 C → A 가 C 의 공급사.
// 왼쪽 → 오른쪽이 수요가 전해지는 방향이다 (고객사의 발주가 1차, 2차 공급사로 번진다).
(() => {
    let DATA = null;
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const load = async () => {
        if (DATA) return DATA;
        const paths = typeof finDataPaths === 'function' ? finDataPaths('kfa_pecr/supply_v1.json') : ['/public/data/kfa_pecr/supply_v1.json'];
        const raw = typeof loadFirstJson === 'function' ? await loadFirstJson(paths, { cache: 'default' })
            : await fetch(paths[0]).then((r) => r.json());
        const C = raw.companies || {};
        const info = {}, supp = {}, cust = {};
        const note = (k, v) => { if (!info[k] || (!info[k].stock && v.stock)) info[k] = v; };
        const add = (map, a, b, why) => {
            const m = (map[a] ||= {});
            const cur = m[b.corp_code];
            if (!cur) m[b.corp_code] = { corp_code: b.corp_code, share: b.share ?? null, why: [why] };
            else { cur.why.push(why); if (b.share != null && (cur.share == null || b.share > cur.share)) cur.share = b.share; }
        };
        Object.entries(C).forEach(([corp, c]) => {
            note(corp, { name: c.name, stock: c.stock || null });
            const self = { corp_code: corp };
            (c.suppliers || []).forEach((x) => {
                note(x.corp_code, { name: x.name, stock: x.stock_code || null });
                const why = `${c.name} 사업보고서의 매입처`;
                add(supp, corp, x, why); add(cust, x.corp_code, { ...self, share: null }, why);
            });
            (c.customers || []).forEach((x) => {
                note(x.corp_code, { name: x.name, stock: x.stock_code || null });
                const why = `${c.name} 사업보고서의 매출처${x.share != null ? ` (매출의 ${(x.share * 100).toFixed(1)}%)` : ''}`;
                add(cust, corp, x, why); add(supp, x.corp_code, { ...self, share: null }, why);
            });
        });
        const ext = {}, ind = {};
        Object.entries(C).forEach(([corp, c]) => { if (c.external) ext[corp] = c.external; if (c.induty) ind[corp] = c.induty; });
        DATA = { info, supp, cust, ext, ind, industries: raw.industries || {}, as_of: raw.generated_at, count: raw.count };
        return DATA;
    };
    const rank = (D) => (a, b) => (b.share ?? -1) - (a.share ?? -1) || (D.info[b.corp_code]?.stock ? 1 : 0) - (D.info[a.corp_code]?.stock ? 1 : 0)
        || b.why.length - a.why.length;

    const LAY = { w: 176, h: 50, gx: 64, gy: 12, pad: 20 };

    const svg = (D, me) => {
        const L = Object.values(D.cust[me] || {}).sort(rank(D)).slice(0, 8);
        const S1 = Object.values(D.supp[me] || {}).sort(rank(D)).slice(0, 10);
        const S2 = S1.map((s) => Object.values(D.supp[s.corp_code] || {}).filter((x) => x.corp_code !== me).sort(rank(D)).slice(0, 3));
        if (!L.length && !S1.length) return null;
        const { w, h, gx, gy, pad } = LAY;
        const cols = { L: pad, M: pad + (L.length ? w + gx : 0) };
        cols.S1 = cols.M + w + gx; cols.S2 = cols.S1 + w + gx;
        const hasS2 = S2.some((x) => x.length);
        // 1차 공급사마다 자기 2차 공급사 줄만큼 높이를 차지한다 (트리)
        const blocks = S1.map((_, i) => Math.max(1, S2[i].length));
        const rowsR = blocks.reduce((a, b) => a + b, 0);
        const rows = Math.max(rowsR, L.length, 1);
        const H = pad * 2 + rows * (h + gy) - gy;
        const W = (hasS2 ? cols.S2 + w : S1.length ? cols.S1 + w : cols.M + w) + pad;
        const yOfRow = (r) => pad + r * (h + gy);
        const center = (n) => pad + ((rows - n) * (h + gy)) / 2;
        const nodes = [], links = [];
        const card = (x, y, corp, role, share, why) => {
            const inf = D.info[corp] || { name: corp };
            nodes.push({ x, y, corp, role, share, why, ...inf });
            return { x, y };
        };
        const meY = pad + ((rows - 1) * (h + gy)) / 2;
        card(cols.M, meY, me, 'me');
        const lTop = center(L.length);
        L.forEach((c, i) => {
            const p = card(cols.L, lTop + i * (h + gy), c.corp_code, 'customer', c.share, c.why);
            links.push([p.x + w, p.y + h / 2, cols.M, meY + h / 2, 'customer']);
        });
        let r = Math.max(0, Math.floor((rows - rowsR) / 2));
        S1.forEach((s, i) => {
            const top = yOfRow(r), bh = blocks[i] * (h + gy) - gy;
            const y = top + (bh - h) / 2;
            card(cols.S1, y, s.corp_code, 's1', s.share, s.why);
            links.push([cols.M + w, meY + h / 2, cols.S1, y + h / 2, 's1']);
            S2[i].forEach((t, j) => {
                const ty = yOfRow(r + j);
                card(cols.S2, ty, t.corp_code, 's2', t.share, t.why);
                links.push([cols.S1 + w, y + h / 2, cols.S2, ty + h / 2, 's2']);
            });
            r += blocks[i];
        });
        // 괄호 모양 연결선: 가로 → 세로 → 가로, 모서리는 둥글게
        const path = ([x1, y1, x2, y2]) => {
            const mx = x1 + (x2 - x1) / 2, rr = Math.min(8, Math.abs(y2 - y1) / 2, (x2 - x1) / 2);
            if (Math.abs(y2 - y1) < 1) return `M${x1},${y1} H${x2 - 2}`;
            const s = y2 > y1 ? 1 : -1;
            return `M${x1},${y1} H${mx - rr} Q${mx},${y1} ${mx},${y1 + s * rr} V${y2 - s * rr} Q${mx},${y2} ${mx + rr},${y2} H${x2 - 2}`;
        };
        const head = [L.length && [cols.L, '고객사'], [cols.M, '선택 기업'], S1.length && [cols.S1, '1차 공급사'], hasS2 && [cols.S2, '2차 공급사']].filter(Boolean);
        const label = (n) => n.role === 'customer' ? (n.share != null ? `매출의 ${(n.share * 100).toFixed(1)}%` : '고객사')
            : n.role === 'me' ? '선택 기업' : n.share != null ? `${(n.share * 100).toFixed(1)}%` : '';
        return `<svg class="sc-svg" viewBox="0 0 ${W} ${H + 22}" width="${W}" height="${H + 22}" role="img" aria-label="공급망">
            ${head.map(([x, t]) => `<text class="sc-col" x="${x + w / 2}" y="14">${t}</text>`).join('')}
            <g transform="translate(0,22)">
            ${links.map((l) => `<path class="sc-l sc-l-${l[4]}" d="${path(l)}"/>`).join('')}
            ${nodes.map((n) => {
                const name = n.name.length > 13 ? n.name.slice(0, 12) + '…' : n.name;
                const sub = [n.stock ? n.stock : '비상장', label(n)].filter(Boolean).join(' · ');
                return `<g class="sc-n sc-${n.role}${n.role !== 'me' ? ' sc-link' : ''}" data-corp="${esc(n.corp)}" data-stock="${esc(n.stock || '')}" data-name="${esc(n.name)}">
                    <title>${esc(n.name)}${n.why ? '\n근거: ' + esc(n.why.join(' · ')) : ''}</title>
                    <rect x="${n.x}" y="${n.y}" width="${w}" height="${h}" rx="12"/>
                    <text class="t1" x="${n.x + w / 2}" y="${n.y + 21}">${esc(name)}</text>
                    <text class="t2" x="${n.x + w / 2}" y="${n.y + 38}">${esc(sub)}</text></g>`;
            }).join('')}</g></svg>`;
    };

    // 해외·비상장 거래처: DART 목록에 없어 블록으로 잇지 못하는 이름 (Vale, Adaro …). 나라는 공시 문장에 있을 때만.
    const externalHtml = (e) => {
        if (!e || !((e.customers || []).length || (e.suppliers || []).length)) return '';
        const chip = (x) => `<span class="sc-ext">${esc(x.name)}${x.country ? ` <small>${esc(x.country)}</small>` : ''}${x.share != null ? ` <small>${(x.share * 100).toFixed(1)}%</small>` : ''}</span>`;
        return `<div class="sc-ext-box"><h4 class="gov-sub">해외·비상장 거래처 (공시에 이름만 있음)</h4>
            ${(e.customers || []).length ? `<p><b>고객사·화주</b> ${e.customers.map(chip).join(' ')}</p>` : ''}
            ${(e.suppliers || []).length ? `<p><b>공급사·수입처</b> ${e.suppliers.map(chip).join(' ')}</p>` : ''}
            <p class="fin-note">DART 에 공시하지 않는 회사라 더 따라갈 수 없습니다. 나라가 비어 있으면 공시에 나라가 적혀 있지 않은 것입니다.</p></div>`;
    };
    // 산업별 구조: 같은 업종(KSIC 두 자리) 회사들이 공시한 거래 상대를 많이 나온 순으로
    const industryHtml = (D, corp) => {
        const k = (D.ind[corp] || '').slice(0, 2);
        const g = k && D.industries[k];
        if (!g || g.companies < 2) return '';
        const list = (a) => a.map(([n, c]) => `<span class="sc-ext sc-ind" data-sc-name="${esc(n)}">${esc(n)} <small>${c}곳</small></span>`).join(' ');
        const ext = (side) => g.external.filter((x) => x.side === side).slice(0, 8).map((x) => `<span class="sc-ext">${esc(x.name)} <small>${x.count}곳</small></span>`).join(' ');
        const ctry = (side) => g.countries.filter((x) => x.side === side).map((x) => `${esc(x.country)} ${x.count}`).join(' · ');
        return `<details class="sc-ext-box"><summary><b>산업 공급망 — ${esc(g.label)}</b> <small>${g.companies}곳 중 ${g.with_links}곳이 거래 상대를 공시</small></summary>
            ${g.top_customers.length ? `<p><b>이 산업의 주요 고객사</b> ${list(g.top_customers)}</p>` : ''}
            ${g.top_suppliers.length ? `<p><b>이 산업의 주요 공급사</b> ${list(g.top_suppliers)}</p>` : ''}
            ${ext('customers') ? `<p><b>해외·비상장 고객</b> ${ext('customers')}</p>` : ''}
            ${ext('suppliers') ? `<p><b>해외·비상장 공급</b> ${ext('suppliers')}${ctry('suppliers') ? ` <small>(나라: ${ctry('suppliers')})</small>` : ''}</p>` : ''}
            <p class="fin-note">같은 업종 회사들의 사업보고서에서 이름이 나온 횟수입니다. 이름을 누르면 그 회사를 엽니다.</p></details>`;
    };

    window.supplyMount = async (root, it) => {
        if (!root) return;
        const corp = it?.dart_corp || it?.corp_code;
        root.replaceChildren();
        if (!corp) return;
        const box = document.createElement('section');
        box.className = 'fin-block fin-block-wide sc-box';
        box.innerHTML = '<h2>공급망 — 고객사와 공급사</h2><p class="fin-loading">공급망을 불러오는 중…</p>';
        root.append(box);
        let D;
        try { D = await load(); } catch { box.querySelector('.fin-loading').textContent = '공급망 자료를 불러오지 못했습니다.'; return; }
        if (!box.isConnected) return;
        const body = svg(D, corp);
        const extHtml = externalHtml(D.ext[corp]);
        const indHtml = industryHtml(D, corp);
        box.innerHTML = `<h2>공급망 — 고객사와 공급사</h2>
            ${body ? `<p class="fin-note">왼쪽에서 오른쪽이 수요가 전해지는 방향입니다. 고객사의 주문이 이 회사를 거쳐 1차·2차 공급사로 번집니다.
                각 회사가 사업보고서 '사업의 내용'에 이름으로 밝힌 주요 매출처·매입처만 이었고, 블록을 누르면 그 회사로 이동합니다.
                2차 공급사는 1차 공급사가 자기 사업보고서에 밝힌 매입처를 한 단계 더 따라간 것이고, 그 회사를 열면 다시 그 회사 기준으로 이어집니다.</p>
            <div class="sc-wrap">${body}</div>`
                : `<p class="fin-note">DART 에 등록된 회사로 이어지는 거래 상대가 공시에 이름으로 나오지 않습니다
                (사업보고서에 'A사'처럼 익명으로 적었거나, 아직 읽지 않은 회사일 수 있습니다).</p>`}
            ${extHtml}${indHtml}
            <p class="fin-note">사업보고서 ${D.count.toLocaleString()}곳 기준 (${esc(D.as_of)}). 비중(%)은 회사가 밝힌 매출 비중입니다.</p>`;
        box.querySelectorAll('[data-sc-name]').forEach((el) => el.addEventListener('click', () => {
            if (typeof window.finOpenCompany === 'function') window.finOpenCompany({ name: el.dataset.scName });
        }));
        box.querySelectorAll('.sc-link').forEach((g) => g.addEventListener('click', () => {
            if (typeof window.finOpenCompany === 'function') {
                window.finOpenCompany({ corp_code: g.dataset.corp, stock_code: g.dataset.stock, name: g.dataset.name });
            }
        }));
    };
})();
