// 시장 미시구조 › 대장주 → 납품사.
//
// Reads leader_suppliers_v1.json (scripts/market_microstructure/
// build_leader_suppliers.py): listed suppliers that annual reports tie to a
// large cap, grouped by industry, with same-day sensitivity and a daily
// re-test of next-day lags. The engine publishes a next-day probability only
// for groups that pass both tests; this file never derives one itself.
// Loaded after market-microstructure.js and uses its msTable / msNum helpers.
window.LeaderSuppliers = (() => {
    let data = null;            // null = not loaded, false = load failed
    let leader = null, group = 'all';

    const load = async () => {
        if (data) return data;
        const d = await loadFirstJson(finDataPaths('leader_suppliers_v1.json')).catch(() => null);
        data = d && d.schema_version === 'leader-suppliers-v1' && (d.leaders || []).length ? d : false;
        return data;
    };
    const cur = () => data.leaders.find((l) => l.code === leader) || data.leaders[0];
    const grp = (l) => l.groups.find((g) => g.id === group) || l.groups[0];

    const signed = (v, d = 2) => (Number.isFinite(v) ? `${v >= 0 ? '+' : ''}${v.toFixed(d)}%` : '—');
    const colored = (v) => `<span class="${msSignCls(v)}">${signed(v)}</span>`;
    const verdict = (g) => {
        if (!g.same) return [g.id === 'rest' ? '업종이 달라 묶음 검정 안 함' : '종목이 적어 묶음 검정 안 함', 'is-muted'];
        const lag = Object.values(g.lags || {}).some((v) => v.confirmed && v.beta > 0);
        if (lag) return ['뒤따르는 시차 확인', 'is-research'];
        return g.same.confirmed ? ['당일 동행 · 뒤따르는 시차 미확인', 'is-muted'] : ['지수 움직임을 빼면 동행도 미확인', 'is-muted'];
    };

    const lagTable = (g) => msTable(['대장주가 +1% 움직인 뒤', '납품사 평균 반응', 't값', '판정'],
        [['당일', g.same], ...Object.entries(data.lags_ko).map(([k, ko]) => [ko, (g.lags || {})[k]])]
            .filter(([, v]) => v).map(([ko, v]) => [finEsc(ko), colored(v.beta), v.t.toFixed(1),
                v.confirmed ? (v.beta > 0 ? '<b class="fin-up">같은 방향 확인</b>' : '<b class="fin-down">반대 방향 확인</b>') : '우연 범위']));

    const nextBlock = (g) => {
        const w = g.walk_forward || {};
        const p = g.next || {};
        const names = { opening: '다음 거래일 시가', closing: '다음 거래일 종가' };
        const probs = Object.entries(names).filter(([h]) => Number.isFinite(p[h]))
            .map(([h, ko]) => msDirSplitRow(ko, { probability: p[h] }, false)).join('');
        const rows = Object.entries(names).filter(([h]) => w[h]).map(([h, ko]) => [finEsc(ko), msNum(w[h].n),
            `${(w[h].up_rate * 100).toFixed(1)}%`, `${(w[h].hit_base * 100).toFixed(1)}%`, `${(w[h].hit * 100).toFixed(1)}%`,
            w[h].confirmed ? '<b class="fin-up">나아짐</b>' : '나아지지 않음']);
        return `
        <h3 class="fin-sub">다음 거래일 방향</h3>
        ${probs || '<p class="fin-note">시차가 확인되지 않아 <b>다음 거래일 확률은 내지 않습니다.</b> 매일 다시 검정하고, 통과하면 여기에 확률이 나옵니다.</p>'}
        ${rows.length ? msTable(['대상', '검증일', '실제 상승일', '대장주 없이 적중', '대장주 넣고 적중', '대장주 효과'], rows) : ''}`;
    };

    const html = () => {
        if (data === null) return '<p class="fin-note">불러오는 중</p>';
        if (!data) return '<p class="fin-note">대장주 → 납품사 자료를 불러오지 못했습니다.</p>';
        const l = cur(), g = grp(l), s = data.summary, ix = data.index_move_pct || {};
        const [text, cls] = verdict(g);
        const members = g.id === 'all' ? l.groups.flatMap((x) => x.members || [])
            : [...(g.members || [])];
        members.sort((a, b) => b.cap_eok - a.cap_eok);
        const tile = (k, v) => `<div class="ls-tile"><span>${finEsc(k)}</span><b class="${msSignCls(v)}">${signed(v)}</b></div>`;
        return `
        <section class="fin-block fin-block-wide">
            <div class="ms-dir-section-head"><h2>대장주가 움직이면 납품사도 따라가나</h2><span class="ms-dir-badge is-muted">연구용 · 매매 신호 아님</span></div>
            <p class="fin-lead">사업보고서에 대장주를 주요 거래처로 적은 상장사 ${msNum(s.suppliers)}곳을 업종별로 묶었습니다.
                ${msDayLabel(data.as_of)} 종가까지, 묶음 ${msNum(s.groups_tested)}개 중 <b>${msNum(s.same_day_confirmed)}개가 대장주와 같은 날 함께 움직였고</b>,
                하루 이상 뒤따르는 시차는 <b>${msNum(s.lag_tests)}번 검정해 ${msNum(s.lag_confirmed)}개</b> 확인됐습니다.</p>
            <h3 class="fin-sub">대장주</h3>
            <div class="co-struct-toggle">${data.leaders.map((x) => `<button class="mm-view-btn ${x === l ? 'on' : ''}" data-ls-leader="${finEsc(x.code)}">${finEsc(x.name)} <small>${x.suppliers}</small></button>`).join('')}</div>
            <h3 class="fin-sub">${finEsc(l.name)} 납품사 업종</h3>
            <div class="co-struct-toggle">${l.groups.map((x) => `<button class="mm-view-btn ${x === g ? 'on' : ''}" data-ls-group="${finEsc(x.id)}">${finEsc(x.label)} <small>${x.count}</small></button>`).join('')}</div>
        </section>
        <section class="fin-block fin-block-wide">
            <div class="ms-dir-section-head"><h2>${finEsc(l.name)} → ${finEsc(g.label)}</h2><span class="ms-dir-badge ${cls}">${finEsc(text)}</span></div>
            <p class="fin-note">${msDayLabel(data.as_of)} 등락률 · 납품사는 단순 평균</p>
            <div class="ls-tiles">${tile(l.name, l.move_pct)}${tile(`${g.label} ${g.count}곳`, g.move_pct)}${tile('코스피', ix.KOSPI)}${tile('코스닥', ix.KOSDAQ)}</div>
            ${g.same ? `
            <h3 class="fin-sub">시차 검정</h3>
            ${lagTable(g)}
            <p class="fin-note">코스피·코스닥 움직임을 뺀 반응입니다. 시차에서는 납품사 자신의 당일 움직임도 뺐습니다. 여러 번 검정하면 우연히 맞는 것이 섞여, 전체 묶음을 함께 보정해 판정합니다. ${msNum(g.n)}거래일 기준.</p>
            ${nextBlock(g)}` : `<p class="fin-note">같은 업종 3곳 이상일 때만 묶음으로 검정합니다. 아래 종목별 수치를 보세요.</p>`}
        </section>
        <section class="fin-block fin-block-wide">
            <h2>납품사 ${members.length}곳</h2>
            ${msTable(['종목', '시장', '업종', '시가총액', '등락률', '당일 반응', '1일 뒤 t값', '근거'], members.map((m) => [
                `${finEsc(m.name)} <small>${finEsc(m.code)}</small>`, m.market === 'KOSDAQ' ? '코스닥' : '코스피', finEsc(m.label),
                `${msNum(m.cap_eok)}억`, colored(m.move_pct), m.same ? colored(m.same.beta) : '—',
                Number.isFinite(m.next_t) ? m.next_t.toFixed(1) : '—',
                `<a class="ls-src" href="${finEsc(m.source)}" target="_blank" rel="noopener">${m.by === 'leader' ? '대장주' : '납품사'} 공시</a>`]))}
            <p class="fin-note">「당일 반응」은 대장주가 지수보다 1% 더 움직인 날의 평균 반응입니다. 종목별 t값은 참고용이며, 종목이 많아 2를 넘는 것이 우연히 여럿 나옵니다.</p>
            <p class="fin-note">거래처 이름을 공시하지 않은 회사는 빠져 있습니다. 최근 보고서의 관계를 과거 주가에도 적용했습니다. 일별 자료라 몇 분·몇 시간 단위의 시차는 볼 수 없습니다. 지주·금융회사와, 시가총액이 대장주의 10% 이상인 회사는 뺐습니다. 자료: DART 사업보고서, 네이버 금융.</p>
        </section>`;
    };

    const wire = (host, repaint) => {
        host.querySelectorAll('[data-ls-leader]').forEach((b) => b.addEventListener('click', () => {
            leader = b.dataset.lsLeader; group = 'all'; repaint();
        }));
        host.querySelectorAll('[data-ls-group]').forEach((b) => b.addEventListener('click', () => { group = b.dataset.lsGroup; repaint(); }));
    };
    // URL segments carry names, like the other tabs: /chain/삼성전자/반도체.
    const segments = () => {
        if (!data || !leader) return [];
        const l = cur(), g = grp(l);
        return g.id === 'all' ? [l.name] : [l.name, g.label];
    };
    const restore = (segs) => {
        if (!data || !segs[0]) return;
        const l = data.leaders.find((x) => x.name === segs[0]);
        if (!l) return;
        leader = l.code;
        group = (l.groups.find((x) => x.label === segs[1]) || { id: 'all' }).id;
    };
    return { load, html, wire, segments, restore, loaded: () => data !== null };
})();
