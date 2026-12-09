// 지분·이사 탭 -- PE/CR 엔진 스냅샷의 `governance` 블록(scripts/dart/dart_kfa/ownership.py)을 그린다.
//   1. 지분: 5% 이상 대량보유자(보유목적·보고일·담보·특별관계자), 최대주주·특수관계인, 상위 지배 사슬
//   2. 이사: 등기이사 임기만료·추천인, 최근 소집공고 후보
//   3. 시뮬레이터: 공시된 블록을 A측/B측/불참으로 나눠 보통·특별결의, 집중투표, 감사위원 3% 룰을 계산
// 블록은 엔진이 공시(특별관계자·공동보유자)로만 묶는다. 화면은 우군을 추정하지 않는다 --
// 다르게 보고 싶으면 사용자가 측을 바꾼다.

let GOV_SIM = { key: null, side: {}, ratio: {}, turnout: 50, restA: 50, seats: null };

const govPct = (v, d = 2) => (Number.isFinite(v) ? `${(v * 100).toFixed(d)}%` : '—');
const govDart = (rcp, text) => (rcp
    ? `<a href="https://dart.fss.or.kr/dsaf001/main.do?rcpNo=${encodeURIComponent(rcp)}" target="_blank" rel="noopener">${text}</a>`
    : text);
const GOV_PURPOSE_NOTE = {
    '경영권 영향': '임원 선임·해임, 정관 변경 등 경영에 영향을 주려는 목적 (일반서식)',
    '일반투자': '배당·지배구조 개선 요구 등 경영권 영향은 아닌 적극적 투자 (약식서식)',
    '단순투자': '의결권 행사 외 회사에 요구하지 않는 투자 (약식서식)',
};

const govHoldersHtml = (g) => {
    const rows = g.major_holders || [];
    if (!rows.length) return '<p class="fin-note">5% 이상 대량보유 보고가 없습니다.</p>';
    return `<table class="co-table pecr-table gov-table">
        <thead><tr><th>보고자</th><th>지분율</th><th>보유목적</th><th>보고일 · 사유</th><th>담보 등</th><th>특별관계자·공동보유자</th></tr></thead>
        <tbody>${rows.map((h) => {
            const rel = (h.related || []).filter((x) => x.name !== h.reporter && (x.shares || 0) > 0);
            const joint = rel.filter((x) => x.joint);
            return `<tr>
                <td><b>${finEsc(h.reporter)}</b></td>
                <td class="num">${govPct(h.ratio)}${Number.isFinite(h.change) && h.change ? `<br><small class="${h.change > 0 ? 'gov-up' : 'gov-down'}">${h.change > 0 ? '+' : ''}${(h.change * 100).toFixed(2)}%p</small>` : ''}</td>
                <td title="${finEsc(GOV_PURPOSE_NOTE[h.purpose] || '')}">${finEsc(h.purpose || (h.form === '약식' ? '단순·일반투자(약식)' : '—'))}</td>
                <td>${govDart(h.receipt, finEsc(h.date || ''))} · ${finEsc(h.form || '')}<br><small>${finEsc((h.reason || '').slice(0, 60))}</small></td>
                <td class="num">${h.pledged_ratio ? `담보 ${govPct(h.pledged_ratio)}` : '—'}</td>
                <td>${rel.length ? `<details><summary>${rel.length}명${joint.length ? ` · 공동보유 ${joint.length}` : ''}</summary>
                    <ul class="gov-list">${rel.slice(0, 40).map((x) => `<li>${finEsc(x.name)} <small>${finEsc(x.relation || x.role || '')}${x.joint ? ' · 공동보유' : ''}</small> ${govPct(x.ratio)}</li>`).join('')}</ul></details>` : '—'}</td>
            </tr>`;
        }).join('')}</tbody></table>
        <p class="fin-note">대량보유 보고는 자본시장법 제147조에 따라 <b>금융위원회·거래소</b>에 내고 DART에 공개됩니다(공정위 아님).
            지분율은 보고자와 특별관계자를 합친 것이며, 보고일 이후 변동은 다음 보고 전까지 반영되지 않습니다. 보유목적에 마우스를 올리면 뜻이 나옵니다.</p>`;
};

// ---------------------------------------------------------------- 주주 구성 원그래프
// 세 조각: 5% 이상 주주(보고자·특별관계자) / 기관(연기금·국책은행·운용사 -- 표결 중립) / 소액주주.
// 자사주는 의결권이 없어 0.5%를 넘으면 회색 조각으로 따로. 계열회사는 이름이 '보험'이어도 기관이 아니다.
const GOV_PIE_INK = { big: '#e8b86d', inst: '#7aa2f7', retail: '#6fcf97', treasury: '#5b6474' };
const govPieModel = (g) => {
    const seen = new Set(), big = [], inst = [];
    const put = (name, ratio, rel) => {
        const n = String(name || '').replace(/\s+/g, '').replace(/외\d*(인|명)?$/, '').replace(/㈜|\(주\)|주식회사/g, '');
        if (!n || !(ratio > 0) || seen.has(n) || /우리사주|^합계|^계$/.test(n)) return;
        seen.add(n);
        (govIsInst(name) && !/계열/.test(rel || '') ? inst : big).push({ name, ratio });
    };
    (g.major_holders || []).forEach((h) => {
        const rel = (h.related || []).filter((x) => (x.ratio || 0) > 0);
        if (rel.length) {
            rel.forEach((x) => put(x.name, x.ratio, x.relation));
            const rest = (h.ratio || 0) - rel.reduce((a, x) => a + x.ratio, 0);
            if (rest > 0.001) put(`${h.reporter} 외`, rest);
        } else put(h.reporter, h.ratio);
    });
    (g.five_pct?.holders || []).forEach((x) => put(x.name, x.ratio, x.relation));
    const vs = g.voting_shares, ts = g.treasury_shares;
    const tr = Number.isFinite(vs) && Number.isFinite(ts) && vs + ts > 0 ? ts / (vs + ts) : (g.treasury_ratio || 0);
    const sum = (a) => a.reduce((t, x) => t + x.ratio, 0);
    const B = sum(big), I = sum(inst), T = tr > 0.005 ? tr : 0;
    return { big, inst, B, I, T, R: Math.max(0, 1 - B - I - T) };
};
const govPieSvg = (slices, size = 150) => {
    const r = size / 2 - 4, c = size / 2;
    let a0 = -Math.PI / 2;
    const arcs = slices.filter((x) => x.v > 0.0005).map((x) => {
        const a1 = a0 + Math.min(x.v, 0.99999) * 2 * Math.PI;
        const p = (a) => `${(c + r * Math.cos(a)).toFixed(2)},${(c + r * Math.sin(a)).toFixed(2)}`;
        const d = `M${c},${c} L${p(a0)} A${r},${r} 0 ${a1 - a0 > Math.PI ? 1 : 0} 1 ${p(a1)} Z`;
        a0 = a1;
        return `<path d="${d}" fill="${x.ink}"><title>${finEsc(x.label)} ${govPct(x.v, 1)}</title></path>`;
    });
    return `<svg class="gov-pie" viewBox="0 0 ${size} ${size}" width="${size}" height="${size}">${arcs.join('')}</svg>`;
};
const govPieHtml = (g, title = '주주 구성') => {
    const m = govPieModel(g);
    if (!(m.B + m.I > 0)) return '';
    const who = (a) => a.slice().sort((x, y) => y.ratio - x.ratio).slice(0, 6).map((x) => `${finEsc(x.name)} ${govPct(x.ratio, 1)}`).join(', ');
    const sl = [
        { k: 'big', label: '5% 이상 주주', v: m.B, who: who(m.big) },
        { k: 'inst', label: '기관 (연기금·국책은행·운용사)', v: m.I, who: who(m.inst) },
        { k: 'retail', label: '소액주주 (개미)', v: m.R, who: '5% 보고에 없는 나머지 전부' },
        { k: 'treasury', label: '자기주식 (의결권 없음)', v: m.T, who: '' },
    ].filter((x) => x.v > 0).map((x) => ({ ...x, ink: GOV_PIE_INK[x.k] }));
    return `<div class="gov-pie-box"><div><h4 class="gov-sub">${finEsc(title)}</h4>${govPieSvg(sl)}</div>
        <ul class="gov-pie-legend">${sl.map((x) => `<li><i style="background:${x.ink}"></i><b>${x.label}</b> ${govPct(x.v, 1)}${x.who ? `<br><small>${x.who}</small>` : ''}</li>`).join('')}</ul></div>
        <p class="fin-note">5% 이상 주주는 대량보유 보고서의 보고자·특별관계자를 한 명씩 더한 것이고, 그중 연기금·국책은행·자산운용사·공제회처럼 표결에 중립인 곳은 '기관'으로 뺐습니다.
            소액주주는 100%에서 나머지를 뺀 값이라 5% 미만 기관도 섞여 있습니다.</p>`;
};

const govControlHtml = (g) => {
    const c = g.control;
    const chain = (g.chain || []).filter(Boolean);
    if (!c && !chain.length) return '';
    const members = (c?.members || []).slice().sort((a, b) => (b.ratio || 0) - (a.ratio || 0));
    return `<h4 class="gov-sub">최대주주·특수관계인 (사업보고서) — 최대주주 ${finEsc(c?.largest || '—')} · 합계 ${govPct(c?.total)}</h4>
        ${members.length ? `<details><summary>특수관계인 ${members.length}명 보기</summary><table class="co-table pecr-table gov-table">
            <thead><tr><th>이름</th><th>관계</th><th>보통주 지분율</th></tr></thead>
            <tbody>${members.map((m) => `<tr><td>${finEsc(m.name)}</td><td>${finEsc(m.relation || '')}</td><td class="num">${govPct(m.ratio)}</td></tr>`).join('')}</tbody>
        </table></details>` : ''}
        ${chain.map((p) => `<p class="fin-note gov-chain">↑ 최대주주 <b>${finEsc(p.name || p.entity || '')}</b>도 상장사입니다 — 그 회사의 최대주주
            <b>${finEsc(p.control?.largest || p.largest || '—')}</b> 측 ${govPct(p.control?.total ?? p.total)}</p>`).join('')}
        <p class="fin-note">사업보고서의 특수관계인은 법적 관계(친족·계열사·임원)이고, 실제로 같은 편인지는 아닙니다 — 따로 5% 보고를 하면 시뮬레이터에서 별도 블록이 됩니다.</p>`;
};

// 스냅샷은 새 정기보고서가 나올 때만 다시 만들어지므로, 남은 기간은 화면을 여는 날 기준으로 다시 잰다
const govMonthsLeft = (d) => (d.tenure_end ? (Date.parse(d.tenure_end) - Date.now()) / (30.4 * 86400e3) : d.months_left);
const govMonthsLabel = (m) => (!Number.isFinite(m) ? '—' : m < 0 ? '만료' : m < 12 ? `${m.toFixed(0)}개월` : `${(m / 12).toFixed(1)}년`);
// 추천인 문구가 이미 '이사회'·'추천위원회'를 말하므로, 따로 표시할 것은 주주제안뿐이다
const GOV_REC_KIND = { shareholder: '주주제안' };

const govBoardHtml = (g) => {
    const ds = g.directors || [];
    if (!ds.length) return '<p class="fin-note">등기이사 현황이 없습니다.</p>';
    const byEnd = {};
    ds.forEach((d) => { const k = (d.tenure_end || '미상').slice(0, 7); byEnd[k] = (byEnd[k] || 0) + 1; });
    const waves = Object.entries(byEnd).sort(([a], [b]) => a.localeCompare(b));
    const total = ds.length;
    const indep = ds.filter((d) => /사외|독립/.test(d.type)).length;
    return `<div class="pecr-lbo-kpis">
            <div><span>등기이사</span><b>${total}명</b></div>
            <div><span>독립(사외)이사</span><b>${indep}명</b></div>
            ${waves.slice(0, 4).map(([k, n]) => `<div><span>${finEsc(k)} 임기만료</span><b>${n}석 <small>(${Math.round(n / total * 100)}%)</small></b></div>`).join('')}
        </div>
        <table class="co-table pecr-table gov-table">
        <thead><tr><th>이름</th><th>구분</th><th>직위·담당</th><th>임기만료</th><th>남은 기간</th><th>추천</th><th>최대주주와의 관계</th></tr></thead>
        <tbody>${ds.map((d) => `<tr>
            <td><b>${finEsc(d.name)}</b></td>
            <td>${finEsc(d.type)}${d.separate_audit && /분리/.test(d.separate_audit) ? ' <small class="gov-tag">분리선출 감사위원</small>' : ''}</td>
            <td><small>${finEsc([d.position, d.job].filter(Boolean).join(' · ').slice(0, 40))}</small></td>
            <td class="gov-date">${finEsc(d.tenure_end || '—')}</td>
            <td class="num">${govMonthsLabel(govMonthsLeft(d))}</td>
            <td>${d.recommender ? `${finEsc(d.recommender)} ${GOV_REC_KIND[d.recommender_kind] ? `<small class="gov-tag">${GOV_REC_KIND[d.recommender_kind]}</small>` : ''}` : '<small>최근 소집공고에 없음</small>'}</td>
            <td><small>${finEsc((d.relation || '—').replace(/\s+/g, ' '))}</small></td>
        </tr>`).join('')}</tbody></table>
        ${(g.nominations || []).length ? `<details><summary>최근 주주총회소집공고 후보 ${g.nominations.length}명 ${g.agm ? `(${govDart(g.agm.receipt, finEsc(g.agm.date || ''))})` : ''}</summary>
            <table class="co-table pecr-table gov-table"><thead><tr><th>후보</th><th>추천인</th><th>분리선출 감사위원</th><th>최대주주와의 관계</th></tr></thead>
            <tbody>${g.nominations.map((n) => `<tr><td>${finEsc(n.name)}</td><td>${finEsc(n.recommender || '—')} ${GOV_REC_KIND[n.recommender_kind] ? `<small class="gov-tag">${GOV_REC_KIND[n.recommender_kind]}</small>` : ''}</td>
                <td>${finEsc(n.separate_audit || '—')}</td><td><small>${finEsc(n.relation || '—')}</small></td></tr>`).join('')}</tbody></table></details>` : ''}
        <p class="fin-note">교체 주기: 이사 임기는 3년을 넘을 수 없고(상법 제383조) 대부분 3년으로 정관에 둡니다. 감사는 취임 후 3년 내 마지막 결산기 정기총회까지(제410조).
            사외(독립)이사는 같은 회사 6년·계열사 합산 9년을 넘겨 재직할 수 없습니다(상법 시행령 제34조). 임기만료가 한 해에 몰리면 그 주총에서 이사회 구성이 크게 바뀔 수 있습니다.
            추천인은 가장 최근 소집공고 기준이라, 그 이전 주총에서 선임된 이사는 비어 있을 수 있습니다.</p>`;
};

// ---------------------------------------------------------------- 시뮬레이터

const govSimDefaults = (g, key) => {
    if (GOV_SIM.key === key) return;
    const side = {}, ratio = {};
    (g.blocs || []).forEach((b) => {
        if (b.dispersed) return;
        side[b.id] = b.side === 'control' ? 'A' : b.side === 'contest' ? 'B' : 'X';
        ratio[b.id] = b.ratio;
    });
    const soon = (g.directors || []).filter((d) => { const m = govMonthsLeft(d); return Number.isFinite(m) && m <= 15; }).length;
    GOV_SIM = { key, side, ratio, turnout: 50, restA: 50, seats: Math.max(1, soon || 2) };
};

const govSimCompute = (g) => {
    const blocs = (g.blocs || []).filter((b) => !b.dispersed);
    const vs = g.voting_shares, ts = g.treasury_shares;
    // 5% 보고 비율은 발행주식 총수 기준, 자기주식은 의결권이 없다 -> 의결권 주식 기준으로 환산
    const f = Number.isFinite(vs) && vs > 0 && Number.isFinite(ts) ? (vs + ts) / vs : 1;
    let named = 0;
    const rows = blocs.map((b) => {
        const r = Math.max(0, GOV_SIM.ratio[b.id] ?? b.ratio) * f;
        named += r;
        // 3% 룰: 최대주주 블록은 특수관계인 합산 3%, 그 밖은 보유자 각자 3%
        const parts = (b.parts && b.parts.length ? b.parts : [b.ratio]).map((p) => p * f);
        const scale = (GOV_SIM.ratio[b.id] ?? b.ratio) / (b.ratio || 1);
        let capped = b.capped_group ? Math.min(r, 0.03) : parts.reduce((s, p) => s + Math.min(p * scale, 0.03), 0);
        const covered = parts.reduce((s, p) => s + p * scale, 0);
        if (!b.capped_group && covered < r - 1e-4) capped += Math.min(r - covered, 0.03);
        return { b, r, capped: Math.min(capped, r), side: GOV_SIM.side[b.id] || 'X' };
    });
    const rest = Math.max(0, 1 - named);
    const rt = GOV_SIM.turnout / 100, ra = GOV_SIM.restA / 100;
    const sum = (k, side) => rows.filter((x) => x.side === side).reduce((s, x) => s + x[k], 0);
    const A = sum('r', 'A') + rest * rt * ra, B = sum('r', 'B') + rest * rt * (1 - ra);
    const A3 = sum('capped', 'A') + rest * rt * ra, B3 = sum('capped', 'B') + rest * rt * (1 - ra);
    return { rows, rest, f, A, B, P: A + B, A3, B3, P3: A3 + B3 };
};

const govSimResult = (g) => {
    const R = g.rules || {};
    const s = govSimCompute(g);
    const { A, B, P } = s;
    if (!(P > 0)) return '<p class="fin-note">출석 의결권이 없습니다. 블록을 A측·B측으로 지정하세요.</p>';
    const pass = (ok) => `<b class="${ok ? 'gov-up' : 'gov-down'}">${ok ? '가결' : '부결'}</b>`;
    const ord = A / P > 0.5 && A >= 0.25;
    const spc = A / P >= 2 / 3 && A >= 1 / 3;
    const blockB = B / P > 1 / 3;
    const n = Math.max(1, Math.min(20, Math.round(GOV_SIM.seats || 1)));
    const seat = (x) => Math.min(n, Math.max(0, Math.ceil(x * (n + 1) / P - 1e-9) - 1));
    const sa = seat(A), sb = seat(B);
    const audit = s.P3 > 0 && s.A3 / s.P3 > 0.5;
    const need = (x) => govPct(Math.max(0, x), 1);
    return `<div class="pecr-lbo-kpis">
            <div><span>출석률 (의결권 주식 기준)</span><b>${govPct(P, 1)}</b></div>
            <div><span>A측 / 출석</span><b>${govPct(A / P, 1)}</b></div>
            <div><span>B측 / 출석</span><b>${govPct(B / P, 1)}</b></div>
            <div><span>A측 / 의결권 총수</span><b>${govPct(A, 1)}</b></div>
        </div>
        <table class="co-table pecr-table gov-table">
        <thead><tr><th>안건 (A측이 올린 안)</th><th>요건</th><th>결과</th><th>근거</th></tr></thead>
        <tbody>
            <tr><td>${finEsc(R.ordinary?.label || '보통결의')}<br><small>${finEsc(R.ordinary?.items || '')}</small></td>
                <td>출석 과반 + 총수 1/4 이상<br><small>A측 ${govPct(A / P, 1)} / 총수 ${govPct(A, 1)}</small></td>
                <td>${pass(ord)}${ord ? '' : `<br><small>출석 기준 ${need(0.5 - A / P)}p 부족</small>`}</td><td><small>${finEsc(R.ordinary?.law || '')}</small></td></tr>
            <tr><td>${finEsc(R.special?.label || '특별결의')}<br><small>${finEsc(R.special?.items || '')}</small></td>
                <td>출석 2/3 + 총수 1/3 이상<br><small>B측이 출석 1/3 초과면 저지 (B측 ${govPct(B / P, 1)})</small></td>
                <td>${pass(spc)}${blockB ? '<br><small>B측 저지 가능</small>' : ''}</td><td><small>${finEsc(R.special?.law || '')}</small></td></tr>
            <tr><td>이사 ${n}명 선임 — 단순투표</td><td>후보마다 보통결의</td>
                <td>${A > B ? `A측 ${n}석` : A < B ? `B측 ${n}석` : '동률'}</td><td><small>${finEsc(R.ordinary?.law || '')}</small></td></tr>
            <tr><td>이사 ${n}명 선임 — 집중투표</td><td>출석 의결권의 1/(${n}+1) 초과마다 1석 보장<br><small>1석 ≈ 출석 ${govPct(1 / (n + 1), 1)}</small></td>
                <td>A측 ${sa}석 · B측 ${sb}석${sa + sb < n ? ` · 경합 ${n - sa - sb}석` : ''}</td>
                <td><small>${finEsc(R.cumulative?.law || '')}<br>${g.large_listed ? '자산 2조원 이상: 정관 배제 불가' : '정관 배제 여부 확인 필요'}</small></td></tr>
            <tr><td>분리선출 감사위원 — 3% 룰</td><td>${g.large_listed ? '최대주주 측 합산 3%, 나머지 각자 3%' : '감사(위원) 선임 시 3% 제한'}<br>
                <small>3% 적용 후 A측 ${govPct(s.A3 / s.P3, 1)} (적용 전 ${govPct(A / P, 1)})</small></td>
                <td>${pass(audit)}</td><td><small>${finEsc(R.audit_3pct?.law || '')}</small></td></tr>
        </tbody></table>
        <p class="fin-note">자기주식 ${Number.isFinite(g.treasury_shares) ? `${Math.round(g.treasury_shares).toLocaleString()}주` : ''}는 의결권이 없어,
            5% 보고 지분율(발행주식 기준)에 ×${s.f.toFixed(4)}를 곱해 의결권 기준으로 바꿨습니다. 집중투표 보장 석수는 양측이 표를 자기 후보에게 몰아준다는 가정입니다.
            전자투표를 도입한 회사는 감사(위원) 선임에 총수 1/4 요건이 적용되지 않습니다(상법 제409조 제3항).
            ${finEsc(R.cumulative?.note || '')} ${finEsc(R.audit_3pct?.note || '')}</p>`;
};

const govSimHtml = (g) => {
    const s = govSimCompute(g);
    const opt = (id, v, l) => `<option value="${v}" ${GOV_SIM.side[id] === v ? 'selected' : ''}>${l}</option>`;
    return `<table class="co-table pecr-table gov-table gov-sim">
        <thead><tr><th>블록 (공시로 묶인 세력)</th><th>지분율 (보고)</th><th>의결권 기준</th><th>3% 룰 적용 후</th><th>보유목적 · 경영진</th><th>표결</th></tr></thead>
        <tbody>${s.rows.map(({ b, r, capped }) => `<tr>
            <td><b>${finEsc(b.label)}</b>${b.control ? ' <small class="gov-tag">최대주주</small>' : ''}
                ${(b.includes || []).length ? `<details><summary><small>${b.includes.length}명 포함</small></summary><small>${b.includes.map(finEsc).join(', ')}</small></details>` : ''}
                <br><small>${finEsc(b.basis || '')}</small></td>
            <td class="num"><label class="gov-in"><input type="number" step="0.01" min="0" max="100" data-gov-ratio="${finEsc(b.id)}"
                value="${((GOV_SIM.ratio[b.id] ?? b.ratio) * 100).toFixed(2)}"><em>%</em></label></td>
            <td class="num">${govPct(r)}</td>
            <td class="num">${govPct(capped)}</td>
            <td><small>${finEsc(b.purpose || '—')}${(b.insiders || []).length ? `<br>이사: ${b.insiders.map(finEsc).join(', ')}` : ''}</small></td>
            <td><select data-gov-side="${finEsc(b.id)}">${opt(b.id, 'A', 'A측')}${opt(b.id, 'B', 'B측')}${opt(b.id, 'X', '불참·기권')}</select></td>
        </tr>`).join('')}
            <tr><td><b>소액주주 (개미)</b> <small>5% 보고에 없는 나머지</small></td><td></td><td class="num">${govPct(s.rest)}</td><td class="num">${govPct(s.rest)}<br><small>각자 3% 미만 가정</small></td>
                <td colspan="2"><div class="pecr-lbo-inputs gov-rest">
                    <label class="pecr-lbo-field">출석률<input type="number" min="0" max="100" step="1" data-gov-k="turnout" value="${GOV_SIM.turnout}"><em>%</em></label>
                    <label class="pecr-lbo-field">그중 A측 찬성<input type="number" min="0" max="100" step="1" data-gov-k="restA" value="${GOV_SIM.restA}"><em>%</em></label>
                </div></td></tr>
        </tbody></table>
        <div class="pecr-lbo-inputs"><label class="pecr-lbo-field">선임할 이사 수 (집중투표)<input type="number" min="1" max="20" step="1" data-gov-k="seats" value="${GOV_SIM.seats}"><em>명</em></label></div>
        <div class="gov-sim-out">${govSimResult(g)}</div>`;
};

// ---------------------------------------------------------------- 지배구조 (기업집단 출자 관계도)
// kfa_pecr/structure_v1.json (dart_kfa/group_structure.py): 계열사들의 최대주주 표와 종속·관계기업
// 지분율로 이은 출자 관계. 공시에 없는 연결은 그리지 않는다.
let GOV_STRUCT = null;
const govStructLoad = async () => {
    if (GOV_STRUCT) return GOV_STRUCT;
    GOV_STRUCT = (await loadFirstJson(finDataPaths('kfa_pecr/structure_v1.json')).catch(() => null)) || { by_corp: {}, groups: {} };
    return GOV_STRUCT;
};
const GOV_KIND = {
    circular: ['순환출자 있음', '계열사 셋 이상이 출자로 고리를 이룹니다 (A → B → C → A).'],
    holding: ['지주회사 체계', '정점 회사가 지주회사(업종코드 64992·7151)이고, 출자 고리가 없습니다.'],
    operating_holding: ['사실상 지주회사 (사업지주형)', '정점 사업회사가 계열사를 거의 모두 직접 보유하고, 계열사끼리 서로 출자하지 않습니다. 법상 지주회사(공정거래법: 자회사 주식가액이 자산총액의 50% 이상)로 신고된 회사는 아닙니다.'],
    cross: ['지주회사 없음 · 계열사 간 출자', '출자 고리는 없지만 정점이 지주회사가 아닌 사업회사입니다.'],
    unknown: ['구조를 판정할 연결이 부족합니다', ''],
};

const govStructHtml = (S, me) => {
    const N = S.nodes || {};
    const meKey = Object.keys(N).find((k) => N[k].corp_code === me);
    const into = {}, outOf = {};
    (S.edges || []).forEach((e) => { (into[e.to] ||= []).push(e); (outOf[e.from] ||= []).push(e); });
    const nm = (k) => finEsc(N[k]?.name || k);
    const tag = (k) => (N[k]?.kind === 'person' ? '' : N[k]?.kind === 'foundation' ? ' <small class="gov-tag">재단</small>'
        : N[k]?.holding ? ' <small class="gov-tag">지주</small>' : N[k]?.listed ? ' <small class="gov-tag">상장</small>' : '');
    const up = (k, depth, seen) => {
        const own = (into[k] || []).slice().sort((a, b) => b.ratio - a.ratio);
        if (!own.length) return '';
        const cos = own.filter((e) => N[e.from]?.kind === 'company');
        const others = own.filter((e) => N[e.from]?.kind !== 'company').slice(0, 4);
        // 개인·재단 주주를 그 회사 바로 아래에 먼저, 그다음 법인 주주를 한 단계씩 위로
        return `<ul class="gov-tree">${others.length ? `<li class="gov-persons">개인·재단: ${others.map((e) => `${nm(e.from)}${tag(e.from)} ${govPct(e.ratio)}`).join(' · ')}</li>` : ''}
            ${cos.map((e) => `<li>↑ <b>${nm(e.from)}</b>${tag(e.from)} ${govPct(e.ratio)}
                ${depth < 4 && !seen.has(e.from) ? up(e.from, depth + 1, new Set([...seen, e.from])) : ''}</li>`).join('')}</ul>`;
    };
    const down = (k) => (outOf[k] || []).filter((e) => N[e.to]?.kind === 'company').sort((a, b) => b.ratio - a.ratio);
    const kids = meKey ? down(meKey) : [];
    const [label, blurb] = GOV_KIND[S.kind] || GOV_KIND.unknown;
    const cov = S.coverage || {};
    return `<div class="gov-struct-head"><b class="gov-kind gov-kind-${finEsc(S.kind)}">${finEsc(label)}</b>
            <span>${finEsc(S.name)} · ${finEsc(blurb)}</span></div>
        ${S.apex ? `<p class="gov-apex">정점: <b>${finEsc(S.apex.name)}</b>${S.apex.holding ? ' (지주회사)' : ''} — 계열사 ${S.apex.reach}곳에 직·간접 출자${S.apex.direct != null ? ` (그중 ${S.apex.direct}곳 직접 보유)` : ''}
            ${(S.apex_owners || []).length ? `<br><small>정점의 최대주주: ${S.apex_owners.slice(0, 5).map((o) => `${finEsc(o.name)} ${govPct(o.ratio)}`).join(' · ')}</small>` : ''}</p>` : ''}
        ${(S.cycles || []).length ? `<p class="gov-cycle">${S.cycles.map((c) => `<b>${finEsc(c.kind)}</b>: ${(c.links || []).map((l) =>
            `${finEsc(l.from)} → ${govPct(l.ratio)} → `).join('')}${finEsc(c.path?.[0] || '')}
            ${(c.via_overseas || []).length ? `<br><small>해외 계열사(${c.via_overseas.map(finEsc).join(', ')})를 거칩니다 — 공정거래법의 순환출자 금지는 국내 계열회사에만 적용되지만,
                상법상 서로 10%를 넘게 가진 회사 사이의 의결권 제한(상법 제369조 제3항)은 따로 다툼이 됩니다.</small>` : ''}
            ${c.component > (c.path || []).length ? `<br><small>작은 지분으로 이 고리에 함께 묶이는 계열사 ${c.component - c.path.length}곳 더 있음</small>` : ''}`).join('<br>')}</p>` : ''}
        <div class="gov-diagram" data-gov-diagram></div>
        <div class="gov-struct-cols">
            <div><h4 class="gov-sub">위로 — 이 회사를 소유한 곳</h4>
                ${meKey && into[meKey] ? up(meKey, 1, new Set([meKey])) : `<p class="fin-note">${meKey === S.apex?.key ? '이 회사가 집단의 정점입니다.' : '최대주주 표가 아직 반영되지 않았습니다.'}</p>`}</div>
            <div><h4 class="gov-sub">아래로 — 이 회사가 소유한 계열사 ${kids.length}곳</h4>
                ${kids.length ? `<ul class="gov-tree">${kids.slice(0, 25).map((e) => {
                    const g = down(e.to);
                    return `<li>↓ <b>${nm(e.to)}</b>${tag(e.to)} ${govPct(e.ratio)}${g.length ? ` <small>— 그 아래 ${g.length}곳: ${g.slice(0, 4).map((x) => `${nm(x.to)} ${govPct(x.ratio, 1)}`).join(', ')}${g.length > 4 ? ' …' : ''}</small>` : ''}</li>`;
                }).join('')}${kids.length > 25 ? `<li><small>외 ${kids.length - 25}곳</small></li>` : ''}</ul>` : '<p class="fin-note">같은 집단 계열사에 대한 출자가 공시에 없습니다.</p>'}</div>
        </div>
        <p class="fin-note">출자 관계는 각 계열사 사업보고서의 최대주주 현황(보통주)과 종속·관계기업 지분율에서만 이었습니다.
            계열사 ${cov.members}곳 중 공시 회사 ${cov.filers}곳, 그중 최대주주 표가 반영된 곳 ${cov.with_owners}곳 — 매일 새 공시로 채워집니다.
            지분율은 회사가 공시한 기준일 값이며, 상호출자는 공정거래법상 금지 대상이라 보이면 표시합니다.</p>`;
};

// ---------------------------------------------------------------- 출자 관계도 (SVG)
// 공정위 소유지분도처럼 위에서 아래로: 맨 위 주주 세 갈래(우호 · 지배 · 그 밖의 대주주), 그 아래 출자 단계별 계열사.
// 그릴 회사는 엔진(group_structure.py)이 규모로 고른 것(show) + 이 회사와 그 위 출자 사슬. 고리는 늘 포함.
// 층 = 가장 긴 출자 경로, 같은 층 순서 = 위아래 이웃의 평균 위치(barycenter), 선 = 둥근 모서리 직각선.
const GOV_DG = { h: 50, gx: 22, gy: 64, perRow: 8, pad: 28 };
const GOV_DG_INK = ['#7aa2f7', '#e0a3c8', '#7dcfb6', '#e5c07b', '#b4a7f5', '#f0a58f', '#8fd3e8', '#c3d88b'];
const GOV_OWNER_BOX = {
    __ally: { cls: 'ally', title: '우호지분', sub: '공시된 공동보유·의결권 합의' },
    __fam: { cls: 'fam', title: '지배지분', sub: '최대주주·특수관계인' },
    __big: { cls: 'other', title: '5% 이상 주주', sub: '최대주주 측이 아닌 대량보유자' },
    __inst: { cls: 'inst', title: '기관', sub: '연기금·국책은행·운용사 (표결 중립)' },
};
// 표결에 중립인 기관: 연기금·공제회·국책은행·운용사·보험. 행동주의 사모펀드(PEF·홀딩스 등)는 기관이 아니다.
const GOV_INST_RE = /국민연금|연금(공단|기금)?|공제회|산업은행|수출입은행|기업은행|정책금융|한국투자공사|자산운용|투자신탁|운용(㈜|주식회사)?$|생명보험|화재해상|손해보험|Vanguard|BlackRock|State Street|Fidelity|Capital (Research|Group)|T\. ?Rowe|Norges|GIC|Temasek|Pension|Asset Management|Investment Management|Investors$/i;
const govIsInst = (name) => GOV_INST_RE.test(String(name || '')) && !/사모|PEF|파트너스|홀딩스|Holdings/i.test(String(name || ''));

const govDiagramModel = (S, meKey, full) => {
    const N = S.nodes || {};
    const isCo = (k) => N[k]?.kind === 'company';
    const coEdges = (S.edges || []).filter((e) => isCo(e.from) && isCo(e.to) && e.from !== e.to);
    const linked = new Set(coEdges.flatMap((e) => [e.from, e.to]));
    let keep;
    if (full) keep = new Set([...linked, ...(meKey ? [meKey] : [])]);
    else {
        keep = new Set(Object.keys(N).filter((k) => isCo(k) && N[k].show));
        if (meKey && isCo(meKey)) {
            // 이 회사와, 가장 큰 지분으로 한 단계씩 올라간 출자 사슬
            keep.add(meKey);
            let k = meKey; const seen = new Set([k]);
            for (;;) {
                const up = coEdges.filter((e) => e.to === k).sort((a, b) => b.ratio - a.ratio)[0];
                if (!up || seen.has(up.from)) break;
                k = up.from; seen.add(k); keep.add(k);
            }
        }
    }
    // 기본 화면은 1% 미만 계열사 지분선을 뺀다 (고리를 이루는 선은 남김) — '전체 보기'에서는 모두
    const inLoop = new Set((S.cycles || []).flatMap((c) => (c.links || []).map((l) => `${l.from}|${l.to}`)));
    const edges = coEdges.filter((e) => keep.has(e.from) && keep.has(e.to)
        && (full || e.ratio >= 0.01 || inLoop.has(`${N[e.from].name}|${N[e.to].name}`)));
    // 주주 세 갈래 → 받는 회사별 합계
    const owners = { __ally: {}, __fam: {}, __big: {}, __inst: {} };
    const addO = (box, to, name, ratio) => {
        const o = (owners[box][to] ||= { ratio: 0, who: [] });
        o.ratio += ratio || 0; o.who.push(`${name}${ratio ? ' ' + govPct(ratio) : ''}`);
    };
    (S.edges || []).forEach((e) => {
        const k = N[e.from]?.kind;
        // 0.5% 미만 개인 지분은 정점 회사가 아니면 선을 긋지 않는다 (임원 소량 보유가 선만 늘린다)
        if ((k === 'person' || k === 'foundation') && keep.has(e.to) && (e.ratio >= 0.005 || e.to === S.apex?.key)) addO('__fam', e.to, N[e.from].name, e.ratio);
    });
    keep.forEach((k) => {
        const h = N[k]?.holders || {};
        (h.friendly || []).forEach((x) => addO(govIsInst(x.name) ? '__inst' : '__ally', k, x.name, x.ratio));
        (h.other || []).filter((x) => (x.ratio || 0) >= 0.05 && x.side !== 'esop')
            .forEach((x) => addO(govIsInst(x.name) ? '__inst' : '__big', k, `${x.name}${x.side === 'contest' ? ' (경쟁)' : ''}`, x.ratio));
    });
    const boxes = ['__ally', '__fam', '__big', '__inst'].filter((b) => Object.keys(owners[b]).length);
    // 고리: DFS 역방향 간선은 층 계산에서만 뺀다
    const out = {}; edges.forEach((e) => (out[e.from] ||= []).push(e));
    const state = {}, back = new Set();
    const dfs = (k) => {
        state[k] = 1;
        (out[k] || []).forEach((e) => { if (state[e.to] === 1) back.add(e); else if (!state[e.to]) dfs(e.to); });
        state[k] = 2;
    };
    [...keep].filter((k) => !edges.some((e) => e.to === k)).concat([...keep]).forEach((k) => { if (!state[k]) dfs(k); });
    const dag = edges.filter((e) => !back.has(e));
    const layer = {}; keep.forEach((k) => (layer[k] = 0));
    for (let i = 0; i < keep.size; i++) {
        let moved = false;
        dag.forEach((e) => { if (layer[e.to] < layer[e.from] + 1) { layer[e.to] = layer[e.from] + 1; moved = true; } });
        if (!moved) break;
    }
    const base = boxes.length ? 1 : 0;
    const L = boxes.length ? [boxes.slice()] : [];
    [...keep].sort((a, b) => (N[b].assets || 0) - (N[a].assets || 0)).forEach((k) => (L[layer[k] + base] ||= []).push(k));
    const layers = L.filter(Boolean);
    const pos = {};
    layers.forEach((row) => row.forEach((k, i) => (pos[k] = i / Math.max(1, row.length - 1))));
    const ups = (k) => [...dag.filter((e) => e.to === k).map((e) => pos[e.from]), ...boxes.filter((b) => owners[b][k]).map((b) => pos[b])];
    const downs = (k) => dag.filter((e) => e.from === k).map((e) => pos[e.to]);
    for (let s = 0; s < 8; s++) {
        const order = s % 2 ? layers.slice(base).reverse() : layers.slice(base);
        order.forEach((row) => {
            const bc = (k) => { const xs = (s % 2 ? downs(k) : ups(k)).filter((x) => x != null); return xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : pos[k]; };
            row.sort((a, b) => bc(a) - bc(b));
            row.forEach((k, i) => (pos[k] = i / Math.max(1, row.length - 1)));
        });
    }
    const { h, gx, gy, perRow, pad } = GOV_DG;
    const maxA = Math.max(1, ...[...keep].map((k) => N[k].assets || 0));
    const inDeg = {};
    edges.forEach((e) => (inDeg[e.to] = (inDeg[e.to] || 0) + 1));
    boxes.forEach((b) => Object.keys(owners[b]).forEach((k) => (inDeg[k] = (inDeg[k] || 0) + 1)));
    // 박스 폭: 규모(자산 제곱근)에 비례 + 받는 화살표 수만큼 여유
    const bw = (k) => GOV_OWNER_BOX[k] ? 230 : Math.max(118 + 70 * Math.sqrt((N[k].assets || 0) / maxA), (inDeg[k] || 0) * 40 + 16);
    const rows = [];
    layers.forEach((row) => { for (let i = 0; i < row.length; i += perRow) rows.push(row.slice(i, i + perRow)); });
    const rowW = (row) => row.reduce((t, k) => t + bw(k) + gx, -gx);
    const width = Math.max(640, ...rows.map((r) => rowW(r) + pad * 2));
    const xy = {};
    rows.forEach((row, ri) => {
        let x = (width - rowW(row)) / 2;
        row.forEach((k) => { xy[k] = { x, y: pad + ri * (h + gy), w: bw(k), row: ri }; x += bw(k) + gx; });
    });
    return { N, edges, back, owners, boxes, xy, width, height: pad * 2 + rows.length * (h + gy) - gy,
        shown: keep.size, total: Object.keys(N).filter(isCo).length };
};

const govTrillion = (v) => (v >= 1e12 ? `${(v / 1e12).toFixed(v >= 1e13 ? 0 : 1)}조` : v >= 1e8 ? `${Math.round(v / 1e8).toLocaleString()}억` : '');

const govDiagramSvg = (S, meKey, full) => {
    const M = govDiagramModel(S, meKey, full);
    if (M.shown < 2) return '';
    const { N, xy } = M, { h, gy } = GOV_DG;
    const ink = {}; let ci = 0;
    const col = (k) => (ink[k] ||= GOV_DG_INK[ci++ % GOV_DG_INK.length]);
    const pct = (r) => (r == null ? '' : r * 100 >= 99.95 ? '100' : r * 100 < 0.05 ? '<0.1' : (r * 100).toFixed(1));
    const chip = (x, y, t, c) => (t ? `<g class="gov-dg-chip"><rect x="${x - 19}" y="${y - 9}" width="38" height="16" rx="8" style="stroke:${c}"/><text x="${x}" y="${y + 3}" style="fill:${c}">${t}</text></g>` : '');
    // 둥근 모서리 직각선
    const elbow = (x1, y1, x2, y2, my) => {
        if (Math.abs(x2 - x1) < 2) return `M${x1},${y1} V${y2}`;
        const r = Math.min(8, Math.abs(x2 - x1) / 2, Math.abs(my - y1), Math.abs(y2 - my)), sx = x2 > x1 ? 1 : -1;
        return `M${x1},${y1} V${my - r} Q${x1},${my} ${x1 + sx * r},${my} H${x2 - sx * r} Q${x2},${my} ${x2},${my + r} V${y2}`;
    };
    // 들고 나는 선을 박스 폭에 나눠 꽂기
    const cx = (k) => xy[k].x + xy[k].w / 2;
    const links = [
        ...M.boxes.flatMap((b) => Object.keys(M.owners[b]).filter((k) => xy[k]).map((k) => ({ from: b, to: k, ratio: M.owners[b][k].ratio, owner: b }))),
        ...M.edges.filter((e) => xy[e.from] && xy[e.to]),
    ];
    const down = links.filter((e) => xy[e.to].row > xy[e.from].row);
    const slot = new Map();
    const spread = (end, other) => {
        const by = {};
        down.forEach((e) => (by[e[end]] ||= []).push(e));
        Object.entries(by).forEach(([k, es]) => {
            es.sort((p, q) => cx(p[other]) - cx(q[other]));
            const W = xy[k].w - 20;
            es.forEach((e, i) => slot.set(`${end}|${e.from}|${e.to}`, xy[k].x + 10 + (es.length === 1 ? W / 2 : (W * i) / (es.length - 1))));
        });
    };
    spread('to', 'from'); spread('from', 'to');
    const lanes = {}; let ln = 0;
    const lane = (k) => (lanes[k] ??= ln++ % 5);
    const linkSvg = links.map((e) => {
        const a = xy[e.from], b = xy[e.to];
        const c = e.owner ? null : col(e.from);
        const cls = e.owner ? `gov-dg-e gov-dg-o-${GOV_OWNER_BOX[e.owner].cls}` : `gov-dg-e${M.back.has(e) ? ' gov-dg-loop' : ''}`;
        let d, lx, ly;
        if (b.row > a.row) {
            const x1 = slot.get(`from|${e.from}|${e.to}`), x2 = slot.get(`to|${e.from}|${e.to}`), y1 = a.y + h, y2 = b.y;
            const my = y2 - gy + 10 + lane(e.from) * 6;
            d = elbow(x1, y1, x2, y2 - 3, my); lx = x2; ly = y2 - 14;
        } else {
            const sx = a.x + a.w, sy = a.y + h / 2 + 7, tx = b.x + b.w, ty = b.y + h / 2 - 7, o = Math.max(sx, tx) + 18 + lane(e.from) * 6;
            d = `M${sx},${sy} H${o - 8} Q${o},${sy} ${o},${sy - 8 * Math.sign(sy - ty)} V${ty + 8 * Math.sign(sy - ty)} Q${o},${ty} ${o - 8},${ty} H${tx + 3}`;
            lx = o; ly = (sy + ty) / 2;
        }
        const tip = e.owner ? M.owners[e.owner][e.to].who.join(' · ') : `${N[e.from].name} → ${N[e.to].name} ${govPct(e.ratio)}`;
        return `<g class="${cls}" data-f="${finEsc(e.from)}" data-t="${finEsc(e.to)}"${c ? ` style="--ink:${c}"` : ''}><title>${finEsc(tip)}</title>
            <path d="${d}" marker-end="url(#gov-dg-arr)"/>${chip(lx, ly, pct(e.ratio), c || 'var(--o-ink)')}</g>`;
    }).join('');
    const nodeSvg = Object.entries(xy).map(([k, p]) => {
        const box = GOV_OWNER_BOX[k];
        if (box) {
            const list = Object.values(M.owners[k]).flatMap((o) => o.who);
            const uniq = [...new Set(list.map((s) => s.replace(/\s[\d.<]+%$/, '')))];
            const lead = k === '__fam' && (S.apex_owners || [])[0] ? `${S.apex_owners[0].name} 등` : uniq.slice(0, 2).join(' · ');
            return `<g class="gov-dg-n gov-dg-owner gov-dg-owner-${box.cls}" data-k="${k}"><title>${finEsc(list.join('\n'))}</title>
                <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${h}" rx="${h / 2}"/>
                <text class="t1" x="${p.x + p.w / 2}" y="${p.y + 20}">${finEsc(box.title)}</text>
                <text class="t2" x="${p.x + p.w / 2}" y="${p.y + 37}">${finEsc((lead + (uniq.length > 2 && k !== '__fam' ? ` 외 ${uniq.length - 2}` : '')).slice(0, 30))}</text></g>`;
        }
        const n = N[k];
        const name = n.name.length > 14 ? n.name.slice(0, 13) + '…' : n.name;
        const sub = [n.listed ? '상장' : '', n.holding ? '지주' : '', n.overseas ? '해외' : '', govTrillion(n.assets || 0)].filter(Boolean).join(' · ');
        const cls = ['gov-dg-n', k === meKey && 'gov-dg-me', k === S.apex?.key && 'gov-dg-apex', n.holding && 'gov-dg-hold', n.overseas && 'gov-dg-ovs'].filter(Boolean).join(' ');
        return `<g class="${cls}" data-k="${finEsc(k)}"><title>${finEsc(n.name)}${n.assets ? ` · 자산 ${govTrillion(n.assets)}` : ''}</title>
            <rect x="${p.x}" y="${p.y}" width="${p.w}" height="${h}" rx="12"/>
            <text class="t1" x="${p.x + p.w / 2}" y="${p.y + (sub ? 21 : 29)}">${finEsc(name)}</text>
            ${sub ? `<text class="t2" x="${p.x + p.w / 2}" y="${p.y + 38}">${finEsc(sub)}</text>` : ''}</g>`;
    }).join('');
    return `<div class="gov-dg-bar"><span class="gov-dg-title">출자 관계도</span>
            <span class="gov-dg-count">${full ? `계열사 ${M.shown}곳 전체` : `규모가 큰 계열사 ${M.shown}곳`} · 집단 ${M.total}곳</span>
            <button type="button" class="gov-dg-toggle" data-gov-dg-full="${full ? '0' : '1'}">${full ? '규모 큰 곳만' : '계열사 전체 보기'}</button></div>
        <div class="gov-dg-legend"><span><i class="lg lg-fam"></i>지배지분</span><span><i class="lg lg-ally"></i>우호지분</span><span><i class="lg lg-other"></i>그 밖의 대주주</span>
            <span><i class="lg lg-me"></i>이 회사</span><span><i class="lg lg-loop"></i>출자 고리</span><span>숫자는 지분율(%), 박스 크기는 자산 규모</span></div>
        <div class="gov-dg-wrap"><svg class="gov-dg" viewBox="0 0 ${M.width} ${M.height}" width="${M.width}" height="${M.height}" role="img" aria-label="${finEsc(S.name)} 출자 관계도">
            <defs><marker id="gov-dg-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M1,1L9,5L1,9" fill="none" stroke="context-stroke" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></marker></defs>
            ${linkSvg}${nodeSvg}</svg></div>`;
};

const govDiagramBind = (host, S, meKey) => {
    const draw = (full) => {
        host.innerHTML = govDiagramSvg(S, meKey, full);
        host.querySelector('[data-gov-dg-full]')?.addEventListener('click', (ev) => draw(ev.currentTarget.dataset.govDgFull === '1'));
        const svg = host.querySelector('svg');
        if (!svg) return;
        const me = svg.querySelector('.gov-dg-me rect');
        const wrap = host.querySelector('.gov-dg-wrap');
        if (me && wrap) wrap.scrollLeft = Math.max(0, +me.getAttribute('x') - wrap.clientWidth / 2 + 80);
        svg.querySelectorAll('.gov-dg-n').forEach((g) => {
            const k = g.dataset.k;
            const n = S.nodes?.[k];
            if (n && k !== meKey && typeof window.finOpenCompany === 'function') {
                g.classList.add('gov-dg-link');
                g.addEventListener('click', () => window.finOpenCompany({ corp_code: n.corp_code, name: n.name }));
            }
            g.addEventListener('mouseenter', () => {
                svg.classList.add('gov-dg-focus');
                svg.querySelectorAll('.gov-dg-e').forEach((e) => e.classList.toggle('on', e.dataset.f === k || e.dataset.t === k));
                g.classList.add('on');
            });
            g.addEventListener('mouseleave', () => {
                svg.classList.remove('gov-dg-focus');
                svg.querySelectorAll('.on').forEach((e) => e.classList.remove('on'));
            });
        });
    };
    draw(false);
};

const govStructFill = (out, snap) => {
    const box = out.querySelector('[data-gov-structure]');
    if (!box) return;
    govStructLoad().then((D) => {
        if (!box.isConnected) return;
        const name = D.by_corp?.[snap.corp_code];
        const S = name && D.groups?.[name];
        box.innerHTML = S ? govStructHtml(S, snap.corp_code)
            : '<p class="fin-note">기업집단 계열회사로 공시된 회사가 아니거나, 집단 관계도가 아직 만들어지지 않았습니다.</p>';
        const dg = S && box.querySelector('[data-gov-diagram]');
        if (dg) govDiagramBind(dg, S, Object.keys(S.nodes || {}).find((k) => S.nodes[k].corp_code === snap.corp_code));
    });
};

const govViewHtml = (snap) => {
    const g = snap.governance;
    if (!g) {
        return `<div class="fin-empty"><p class="fin-empty-title">이 회사의 지분·이사 데이터가 아직 없습니다</p>
            <p>다음 엔진 스냅샷 갱신 때 대량보유 보고·임원 현황·소집공고를 읽어 채웁니다.</p></div>`;
    }
    govSimDefaults(g, snap.corp_code || snap.entity);
    return `<section class="pecr-section"><h3>지배구조 — 기업집단 출자 관계</h3><div data-gov-structure><p class="fin-loading">관계도를 불러오는 중…</p></div></section>
        <section class="pecr-section"><h3>지분 — 5% 이상 주주 (대량보유 보고)</h3>${govPieHtml(g)}${govHoldersHtml(g)}${govControlHtml(g)}</section>
        <section class="pecr-section"><h3>이사회 — 임기·추천인</h3>${govBoardHtml(g)}</section>
        <section class="pecr-section"><h3>경영권 표 대결 시뮬레이터</h3>
            <p class="fin-note">블록은 공시로만 묶었습니다(5% 보고서가 서로를 특별관계자·공동보유자로 적은 경우). 우군 여부는 추정하지 않으니, 다르게 보려면 표결 칸에서 측을 바꾸거나 지분율을 고치세요.</p>
            <div class="gov-sim-box">${govSimHtml(g)}</div></section>
        <p class="fin-note">${finEsc(g.basis || '')}</p>`;
};

const govBind = (out, snap) => {
    const g = snap?.governance;
    if (!g) return;
    govStructFill(out, snap);
    const box = out.querySelector('.gov-sim-box');
    if (!box) return;
    const redrawResult = () => { const o = box.querySelector('.gov-sim-out'); if (o) o.innerHTML = govSimResult(g); };
    const redrawAll = () => { box.innerHTML = govSimHtml(g); wire(); };
    const wire = () => {
        box.querySelectorAll('[data-gov-side]').forEach((el) => el.addEventListener('change', () => {
            GOV_SIM.side[el.dataset.govSide] = el.value; redrawAll();
        }));
        box.querySelectorAll('[data-gov-ratio]').forEach((el) => el.addEventListener('change', () => {
            const v = Number(el.value);
            if (Number.isFinite(v)) GOV_SIM.ratio[el.dataset.govRatio] = Math.max(0, Math.min(100, v)) / 100;
            redrawAll();
        }));
        box.querySelectorAll('[data-gov-k]').forEach((el) => el.addEventListener('input', () => {
            const v = Number(el.value);
            if (!Number.isFinite(v)) return;
            GOV_SIM[el.dataset.govK] = el.dataset.govK === 'seats' ? Math.max(1, Math.min(20, Math.round(v))) : Math.max(0, Math.min(100, v));
            redrawResult();
        }));
    };
    wire();
};
