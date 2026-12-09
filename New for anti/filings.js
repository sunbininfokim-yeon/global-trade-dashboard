// 공시 목록 -- 한국은 DART, 미국은 SEC EDGAR. 누르면 원문이 새 탭에서 열린다.
//   한국: /api/dart-filings?corp=<corp_code> (워커가 OpenDART list.json 을 회사당 하루 한 번 받아 KV 캐시)
//         워커가 안 되면 엔진 스냅샷에 이미 있는 접수번호(정기보고서·5% 보고·소집공고·감사보고서)로 대신한다.
//   미국: /api/sec-filings?ticker=<TICKER> (워커가 data.sec.gov submissions JSON 을 하루 한 번 받아 KV 캐시)
(() => {
    const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const dartUrl = (rcp) => `https://dart.fss.or.kr/dsaf001/main.do?rcpNo=${encodeURIComponent(rcp)}`;
    const ymd = (s) => (s && /^\d{8}$/.test(s) ? `${s.slice(0, 4)}-${s.slice(4, 6)}-${s.slice(6)}` : s || '');

    // 공시 종류: 화면의 거르기 단추. 이름 정규식 하나로 나눈다.
    const KR_KIND = [
        ['정기', /사업보고서|반기보고서|분기보고서/],
        ['감사', /감사보고서/],
        ['주요사항', /주요사항|합병|분할|유상증자|무상증자|자기주식|전환사채|신주인수권|교환사채|영업양수|영업양도|타법인주식/],
        ['지분', /대량보유|임원ㆍ주요주주|임원·주요주주|최대주주|소유상황/],
        ['주총', /주주총회|소집공고/],
    ];
    const US_KIND = [
        ['정기', /^(10-K|10-Q|20-F|40-F)(\/A)?$/],
        ['수시', /^(8-K|6-K)(\/A)?$/],
        ['위임장', /^(DEF 14A|DEFA14A|PRE 14A)$/],
        ['지분', /^(SC 13D|SC 13G|SCHEDULE 13D|SCHEDULE 13G|4|3|5)(\/A)?$/],
        ['증권신고', /^(S-1|S-3|S-4|F-1|F-3|424B\d)(\/A)?$/],
    ];
    const kindOf = (table, s) => (table.find(([, re]) => re.test(s)) || ['기타'])[0];

    // 스냅샷에 이미 있는 접수번호 -- 워커 목록이 없을 때의 대체
    const fromSnapshot = (snap) => {
        if (!snap) return [];
        const out = [], seen = new Set();
        const add = (rcp, name, date) => {
            if (!rcp || seen.has(rcp)) return;
            seen.add(rcp);
            out.push({ rcept_no: rcp, report_nm: name, rcept_dt: (date || rcp.slice(0, 8)).replace(/-/g, '') });
        };
        const R = snap.receipts || {};
        const fy = snap.fiscal_year;
        if (R.FY) add(R.FY, `사업보고서 (${fy}.12)`);
        if (R.Q3) add(R.Q3, '분기보고서 (3분기)');
        if (R.H1) add(R.H1, '반기보고서');
        if (R.Q1) add(R.Q1, '분기보고서 (1분기)');
        if (snap.audit?.receipt) add(snap.audit.receipt, `감사보고서 (${snap.audit.period_end || fy || ''})`);
        const g = snap.governance || {};
        (g.major_holders || []).forEach((h) => add(h.receipt, `주식등의대량보유상황보고서 (${h.reporter})`, h.date));
        if (g.agm?.receipt) add(g.agm.receipt, g.agm.title || '주주총회소집공고', g.agm.date);
        return out.sort((a, b) => b.rcept_no.localeCompare(a.rcept_no));
    };

    const table = (rows, kinds, link) => {
        const counts = {};
        rows.forEach((r) => { counts[r.kind] = (counts[r.kind] || 0) + 1; });
        const chips = ['전체', ...kinds.map(([k]) => k), '기타'].filter((k) => k === '전체' || counts[k]);
        return `<div class="fl-chips">${chips.map((k, i) => `<button type="button" class="fl-chip${i ? '' : ' on'}" data-fl-kind="${esc(k)}">${esc(k)}${k === '전체' ? '' : ` <small>${counts[k]}</small>`}</button>`).join('')}</div>
            <table class="co-table fl-table"><thead><tr><th>접수일</th><th>보고서</th><th>제출인</th></tr></thead><tbody>
            ${rows.map((r) => `<tr data-fl-row="${esc(r.kind)}"><td class="gov-date">${esc(r.date)}</td>
                <td><a href="${esc(link(r))}" target="_blank" rel="noopener">${esc(r.name)}</a> <small class="gov-tag">${esc(r.kind)}</small></td>
                <td><small>${esc(r.by || '')}</small></td></tr>`).join('')}
            </tbody></table>`;
    };

    const wire = (root) => {
        root.querySelectorAll('[data-fl-kind]').forEach((b) => b.addEventListener('click', () => {
            root.querySelectorAll('[data-fl-kind]').forEach((x) => x.classList.toggle('on', x === b));
            const k = b.dataset.flKind;
            root.querySelectorAll('[data-fl-row]').forEach((tr) => { tr.hidden = k !== '전체' && tr.dataset.flRow !== k; });
        }));
    };

    const shell = (root, title, body, note) => {
        root.innerHTML = `<section class="fin-block fin-block-wide fl-box"><details open><summary><h3 class="fl-title">${title}</h3></summary>${body}
            <p class="fin-note">${note}</p></details></section>`;
        wire(root);
    };

    const corpFor = async (it) => {
        if (it.dart_corp) return it.dart_corp;
        const code = String(it.yahoo || '').replace(/\.(KS|KQ)$/i, '');
        if (!/^\d{6}$/.test(code) || typeof pecrIndex !== 'function') return null;
        const idx = await pecrIndex().catch(() => ({}));
        return Object.keys(idx).find((k) => idx[k].stock_code === code) || null;
    };

    const mountKr = async (root, it, rev) => {
        const code = String(it.yahoo || '').replace(/\.(KS|KQ)$/i, '');
        const corp = await corpFor(it);
        let rows = null, live = false;
        try {
            const q = corp ? `corp=${encodeURIComponent(corp)}` : `stock=${encodeURIComponent(code)}`;
            const res = await fetch(`/api/dart-filings?${q}`);
            if (res.ok) { const j = await res.json(); if (Array.isArray(j.list)) { rows = j.list; live = true; } }
        } catch { /* 로컬 정적 서버에서는 /api 가 없다 */ }
        if (!rows) {
            const snap = corp && typeof pecrLoad === 'function' ? await pecrLoad(corp).catch(() => null) : null;
            rows = fromSnapshot(snap);
        }
        if (root.dataset.flRev !== rev) return;
        if (!rows.length) { root.innerHTML = ''; return; }
        const list = rows.map((r) => {
            const name = String(r.report_nm || '').replace(/\s+/g, ' ').trim();
            return { name, date: ymd(r.rcept_dt), by: r.flr_nm, rcp: r.rcept_no, kind: kindOf(KR_KIND, name) };
        });
        shell(root, `DART 공시 <small>${list.length}건</small>`, table(list, KR_KIND, (r) => dartUrl(r.rcp)),
            live ? '최근 1년 OpenDART 공시 목록(하루 한 번 갱신). 보고서명을 누르면 DART 원문이 새 탭에서 열립니다.'
                : '엔진 스냅샷이 읽은 보고서만 보입니다(정기보고서·5% 보고·소집공고·감사보고서). 보고서명을 누르면 DART 원문이 열립니다.');
    };

    const mountUs = async (root, it, rev) => {
        const t = String(it.yahoo || '').toUpperCase();
        let j = null;
        try {
            const res = await fetch(it.sec_cik ? `/api/sec-filings?cik=${encodeURIComponent(it.sec_cik)}` : `/api/sec-filings?ticker=${encodeURIComponent(t)}`);
            if (res.ok) j = await res.json();
        } catch { /* 로컬에서는 없다 */ }
        if (root.dataset.flRev !== rev) return;
        if (!j || !Array.isArray(j.list) || !j.list.length) {
            root.innerHTML = it.sec_cik ? '<p class="fin-note">이 법인은 SEC 에 낸 서류가 없거나 목록이 비어 있습니다 (공시 없음).</p>' : '';
            return;
        }
        if (!it.sec_cik) usHolders(root, t, rev);
        else if (!j.list.some((r) => /^(10-K|20-F|40-F|10-Q|S-1|F-1|424B\d)/.test(r.form))) {
            setTimeout(() => { if (root.dataset.flRev === rev) root.insertAdjacentHTML('afterbegin', '<p class="fin-note"><b>재무제표 공시 없음</b> — 연차·분기보고서나 증권 발행 서류가 없습니다. 아래는 이 법인이 다른 회사의 주주로서 낸 서류입니다.</p>'); }, 0);
        }
        const list = j.list.map((r) => ({ name: `${r.form}${r.desc ? ` — ${r.desc}` : ''}`, form: r.form, date: r.date, by: r.by || '', url: r.url, kind: kindOf(US_KIND, r.form) }));
        shell(root, `SEC 공시 <small>${esc(j.name || t)} · ${list.length}건</small>`, table(list, US_KIND, (r) => r.url),
            'SEC EDGAR 최근 공시(하루 한 번 갱신). 양식을 누르면 EDGAR 원문이 새 탭에서 열립니다. 10-K 연차·10-Q 분기·8-K 수시·DEF 14A 위임장·SC 13D/G 5% 보유·Form 4 내부자 거래.');
    };

    // 미국 5% 이상 주주 (Schedule 13D/13G) + 차등의결권. 클래스마다 따로 원그래프를 그린다.
    // S&P 500·나스닥 100 여부는 묻지 않는다: 13D/G 는 상장사면 누구나 받는 공시다.
    let US_MEMBERS = null;
    const usMember = async (t) => {
        if (!US_MEMBERS && typeof loadFirstJson === 'function') {
            const d = await loadFirstJson(finDataPaths('us_index_members_v1.json')).catch(() => null);
            US_MEMBERS = d ? { sp500: new Set(d.sp500 || []), ndx: new Set(d.ndx || []), sources: d.sources || {} } : { sp500: new Set(), ndx: new Set(), sources: {} };
        }
        const k = t.replace('.', '-');
        return [US_MEMBERS?.sp500.has(k) && 'S&P 500', US_MEMBERS?.ndx.has(k) && '나스닥 100'].filter(Boolean);
    };
    const usHolders = async (root, t, rev) => {
        const idx = await usMember(t);
        if (root.dataset.flRev !== rev) return;
        if (!idx.length) {
            const n = document.createElement('p');
            n.className = 'fin-note';
            n.textContent = '지분 구조(5% 이상 보유·차등의결권)는 S&P 500·나스닥 100 구성 종목만 보여 줍니다.';
            root.prepend(n);
            return;
        }
        let j = null;
        try { const res = await fetch(`/api/sec-holders?ticker=${encodeURIComponent(t)}`); if (res.ok) j = await res.json(); } catch { /* 로컬 */ }
        if (root.dataset.flRev !== rev || !j || !(j.holders || []).length || typeof govPieSvg !== 'function') return;
        const byClass = {};
        j.holders = j.holders.filter((h) => h.ratio > 0);
        if (!j.holders.length) return;
        j.holders.forEach((h) => (byClass[h.class || '보통주'] ||= []).push(h));
        const pct = (v) => `${(v * 100).toFixed(1)}%`;
        const pies = Object.entries(byClass).map(([cls, hs]) => {
            const inst = hs.filter((h) => govIsInst(h.name)), big = hs.filter((h) => !govIsInst(h.name));
            const sum = (a) => a.reduce((s, h) => s + (h.ratio || 0), 0);
            const sl = [
                { label: '5% 이상 주주', v: sum(big), ink: GOV_PIE_INK.big, who: big.map((h) => `${esc(h.name)} ${pct(h.ratio)}`).join(', ') },
                { label: '기관 (패시브·연기금·운용사)', v: sum(inst), ink: GOV_PIE_INK.inst, who: inst.map((h) => `${esc(h.name)} ${pct(h.ratio)}`).join(', ') },
                { label: '그 밖의 주주 (소액 포함)', v: Math.max(0, 1 - sum(big) - sum(inst)), ink: GOV_PIE_INK.retail, who: '' },
            ].filter((x) => x.v > 0.0005);
            return `<div class="gov-pie-box"><div><h4 class="gov-sub">${esc(cls)}</h4>${govPieSvg(sl, 130)}</div>
                <ul class="gov-pie-legend">${sl.map((x) => `<li><i style="background:${x.ink}"></i><b>${x.label}</b> ${pct(x.v)}${x.who ? `<br><small>${x.who}</small>` : ''}</li>`).join('')}</ul></div>`;
        }).join('');
        // 워커 v4: { per_share: {A:1,B:10}, shares: {A:..,B:..,C:..} } (v3 이전은 per_share 만)
        const ps = j.votes?.per_share || (j.votes && !j.votes.shares ? j.votes : null);
        const cs = j.votes?.shares || null;
        let v = '';
        if (ps && Object.keys(ps).length > 1) {
            const VINK = ['#e8b86d', '#f08a8a', '#7aa2f7', '#6fcf97'];
            const cls = Object.keys({ ...(cs || {}), ...ps }).sort();
            const vt = cls.map((c) => ({ c, s: cs?.[c] ?? null, n: ps[c] ?? 0 })).map((x, i) => ({ ...x, ink: VINK[i % 4], v: Number.isFinite(x.s) ? x.s * x.n : null }));
            const tot = vt.reduce((a, x) => a + (x.v || 0), 0), stot = vt.reduce((a, x) => a + (x.s || 0), 0);
            const pie = tot > 0 && vt.every((x) => x.v !== null)
                ? `<div class="gov-pie-box"><div><h4 class="gov-sub">의결권 기준</h4>${govPieSvg(vt.filter((x) => x.v > 0).map((x) => ({ label: `Class ${x.c}`, v: x.v / tot, ink: x.ink })), 130)}</div>
                    <ul class="gov-pie-legend">${vt.map((x) => `<li><i style="background:${x.v ? x.ink : '#5b6474'}"></i><b>Class ${esc(x.c)}</b> 의결권 ${pct(x.v / tot)} · 주식 수 ${pct(x.s / stot)}<br><small>${(x.s / 1e6).toLocaleString(undefined, { maximumFractionDigits: 0 })}백만 주 × 주당 ${x.n}표</small></li>`).join('')}</ul></div>` : '';
            v = `${pie}<p class="fin-note"><b>차등의결권</b> — ${cls.map((c) => `Class ${esc(c)} 주당 ${ps[c] ? `${ps[c]}표` : '의결권 없음'}`).join(' · ')}.
                주식 수 비중과 의결권 비중이 크게 다를 수 있습니다 (<a href="${esc(j.proxy)}" target="_blank" rel="noopener">위임장 원문</a>).</p>`;
        }
        const box = document.createElement('section');
        box.className = 'fin-block fin-block-wide fl-box';
        box.innerHTML = `<h3 class="fl-title">주주 구성 — 5% 이상 보유 공시 (Schedule 13D/13G) <small>${esc(idx.join(' · '))}</small></h3>${pies}${v}
            <p class="fin-note">각 보유자의 가장 최근 13D/13G 기준이고 클래스(보통주 종류)마다 따로 셉니다. 원문: ${j.holders.slice(0, 6).map((h) => `<a href="${esc(h.url)}" target="_blank" rel="noopener">${esc(h.name)}</a>`).join(', ')}</p>`;
        root.prepend(box);
    };

    window.filingsMount = (root, it) => {
        if (!root || !it) return;
        const rev = String(Date.now() + Math.random());
        root.dataset.flRev = rev;
        root.innerHTML = '';
        const kr = !it.sec_entity && (it.unlisted || it.dart_corp || /^\d{6}(?:\.(?:KS|KQ))?$/i.test(it.yahoo ?? ''));
        (kr ? mountKr : mountUs)(root, it, rev).catch(() => { if (root.dataset.flRev === rev) root.innerHTML = ''; });
    };
})();
