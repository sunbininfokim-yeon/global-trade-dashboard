/* "날씨가 단수에 준 영향": the weather-vs-yield analysis a country forecast
 * JSON may carry under `analysis` (korea/analysis.py writes it). Shown on the
 * country's left panel in the crop monitor, under the ENSO cards.
 *
 *   analysis.national.seasons[]   year, yield_kg_10a, trend_kg_10a, gap_pct
 *   analysis.regions[key]         label_ko, drivers[], worst[], latest{}
 */
(() => {
    const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
    const pct = (v) => (v == null ? '—' : `${v > 0 ? '+' : ''}${Number(v).toFixed(1)}%`);
    const col = (v) => (v == null ? '#94a3b8' : v <= -3 ? '#f87171' : v < 0 ? '#fbbf24' : '#86efac');
    const tone = (v) => `<span style="color:${col(v)};font-weight:600;">${pct(v)}</span>`;
    const row = (a, b, c) => `<div class="climate-table-row" style="align-items:baseline;"><span style="flex:1;">${a}</span><span style="width:30%;text-align:right;">${b}</span><span style="width:26%;text-align:right;">${c}</span></div>`;

    function driverLine(d) {
        const dir = d.pct_per_sd >= 0 ? '많을수록(높을수록) 단수 ↑' : '많을수록(높을수록) 단수 ↓';
        return `<div class="climate-sub">${esc(d.label_ko)}: ${dir} <span style="color:#94a3b8;">(1표준편차당 ${pct(d.pct_per_sd)}, 상관 ${d.corr})</span></div>`;
    }

    function standout(s) {
        return `${esc(s.label_ko)} ${s.value}${esc(s.unit)} (평년 ${s.normal}${esc(s.unit)}, ${pct(s.push_pct)})`;
    }

    function card(fc) {
        const a = fc?.analysis;
        if (!a?.regions || !Object.keys(a.regions).length) return '';
        const regions = Object.values(a.regions);
        const latestYear = regions[0]?.latest?.year;
        const nat = a.national?.seasons || [];
        const natLast = nat[nat.length - 1];
        const natWorst = [...nat].sort((x, y) => x.gap_pct - y.gap_pct).slice(0, 5);

        const head = natLast ? `<div class="climate-sub" style="margin-bottom:6px;">${natLast.year}년 전국 <b>${natLast.yield_kg_10a}kg/10a</b>, 추세 ${natLast.trend_kg_10a}kg/10a 대비 ${tone(natLast.gap_pct)}.
            과거 가장 나빴던 해: ${natWorst.map((s) => `${s.year} ${pct(s.gap_pct)}`).join(' · ')}</div>` : '';

        const table = `<div class="climate-table-row" style="color:#64748b;font-size:10px;"><span style="flex:1;">권역 (${latestYear}년)</span><span style="width:30%;text-align:right;">실제 / 추세 대비</span><span style="width:26%;text-align:right;">날씨가 가리킨 쪽</span></div>`
            + regions.map((r) => row(esc(r.label_ko), `${r.latest.yield_kg_10a} ${tone(r.latest.gap_pct)}`, tone(r.latest.weather_effect_pct))).join('');

        const why = regions.map((r) => {
            const st = r.latest.standouts || [];
            return st.length ? `<div class="climate-sub"><b>${esc(r.label_ko)}</b>: ${st.map(standout).join(' · ')}</div>` : '';
        }).join('');

        const drivers = regions.map((r) => `<div class="climate-sub" style="margin-top:6px;"><b>${esc(r.label_ko)}</b></div>${r.drivers.filter((d) => Math.abs(d.corr) >= 0.25).slice(0, 3).map(driverLine).join('') || '<div class="climate-sub">뚜렷한 날씨 지표 없음</div>'}`).join('');

        const worst = regions.map((r) => `<div class="climate-sub" style="margin-top:6px;"><b>${esc(r.label_ko)}</b></div>`
            + r.worst.map((w) => `<div class="climate-sub">${w.year}년 ${tone(w.gap_pct)}${w.standouts.length ? ` · ${w.standouts.map(standout).join(' · ')}` : ''}</div>`).join('')).join('');

        const skill = regions.filter((r) => r.model?.beats_trend).map((r) => esc(r.label_ko));
        return `<div class="climate-card">
            <h3>날씨가 단수에 준 영향 <span class="src-tag">${esc(a.national?.source_ko ? '통계청 · NASA POWER' : 'NASA POWER')}</span></h3>
            ${head}
            ${table}
            ${why ? `<div class="climate-sub" style="margin-top:6px;color:#cbd5e1;">${latestYear}년 평년과 가장 달랐던 날씨</div>${why}` : ''}
            <details class="climate-fold" style="margin-top:6px;">
                <summary class="climate-click" style="cursor:pointer;font-size:11px;color:#7dd3fc;list-style:none;">무엇이 단수를 움직였나 (${nat.length ? `${nat[0].year}~${natLast.year}` : '과거'}) ▾</summary>
                ${drivers}
            </details>
            <details class="climate-fold" style="margin-top:6px;">
                <summary class="climate-click" style="cursor:pointer;font-size:11px;color:#7dd3fc;list-style:none;">흉작 해와 그때의 날씨 ▾</summary>
                ${worst}
            </details>
            <div class="climate-sub" style="margin-top:6px;">${esc(a.method_ko || '')}
                ${skill.length ? `날씨 모델이 추세만 쓴 예측을 과거에 이긴 권역: ${skill.join(', ')}. 나머지는 참고용입니다.` : '날씨 모델이 추세만 쓴 예측을 과거에 이기지 못해, 수치는 참고용입니다.'}</div>
        </div>`;
    }

    window.YieldAnalysis = { card };
})();
