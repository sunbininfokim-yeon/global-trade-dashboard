(() => {
    let data, pending, failed = false;
    const esc = v => String(v).replace(/[&<>"']/g, c => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[c]));
    const install = d => {
        if (d?.version !== 1 || !d.sites || !Array.isArray(d.sources)) throw Error('CCUS schema');
        data = d;
        window.ResourceStudy?.install(d);
        failed = false;
    };
    const load = () => pending ||= fetch('/public/data/ccus_ep.json', {cache:'no-cache'})
        .then(r => { if (!r.ok) throw Error(r.status); return r.json(); }).then(install)
        .catch(e => { failed = true; pending = null; console.error('[CCUS]', e); });
    const link = (r, title) => `<a href="${/^https:\/\//.test(r.url) ? esc(r.url) : '#'}" target="_blank" rel="noopener noreferrer">${esc(title)} ↗</a>`;
    const permitsOf = r => (r.permits || []).map(id=>data.sources.find(x=>x.id===id)).filter(Boolean);
    const permitLabel = p => p.date+' 시추 허가 · '+p.wells.join(', ');
    const source = r => `<article class="rm-small">
        <div class="rm-dim">${esc(regions[r.region] || r.region)} · ${esc(r.agency)} · ${esc(r.kind)} · ${esc(r.date || '상시 자료')}</div>
        ${link(r, r.title_ko || r.title)}
        ${r.period ? `<div>실적 기간 · ${esc(r.period)}</div>` : ''}
        ${r.summary ? `<p>${esc(r.summary)}</p>` : ''}
        ${permitsOf(r).map(p=>`<div>${link(p, permitLabel(p))}</div>`).join('')}</article>`;
    const monthOf = r => r.date?.slice(0,7) || '상시 자료';
    const topics = {all:'전체 주제', ccus:'포집·운송·저장·활용', ep:'탐사·생산', policy:'정책·규제', outlook:'에너지 전망'};
    const regions = {USA:'미국',AUS:'호주',NOR:'노르웨이',GBR:'영국',BRA:'브라질',CAN:'캐나다',IDN:'인도네시아',MYS:'말레이시아',JPN:'일본',KOR:'한국',CHN:'중국',IND:'인도',SAU:'사우디아라비아',DEU:'독일',DNK:'덴마크',NLD:'네덜란드',ISL:'아이슬란드',CHL:'칠레',EU:'EU','세계':'세계'};
    const draft = (month,topic,region,rows) => {
        if (!/^\d{4}-\d{2}$/.test(month)) return '<p class="rm-small">자료 기준 월을 선택하면 월보 초안을 내려받을 수 있습니다.</p>';
        if (!rows.length) return '<p class="rm-small">선택한 조건에 해당하는 자료가 없습니다.</p>';
        const name = region==='all'?'전체 지역':regions[region];
        const lines = [`# ${month} CCUS · 석유가스 월보 초안`, '',
            `${name} · ${topics[topic]} · 기준 월 자료 ${rows.length}건`, '',
            '발표·행사 등 자료 기준 월로 선정했습니다. 관련 시추 허가는 참고 자료로 첨부합니다.', ''];
        // Agency titles and summaries may contain literal Markdown or HTML.
        const plain = v => esc(String(v).replace(/\s+/g,' ').trim()).replace(/([\\*`_{}[\]~|])/g,'\\$1');
        const cite = (r,label) => /^https:\/\//.test(r.url)
            ? `[${plain(label)}](<${r.url.replace(/[<>\s]/g,encodeURIComponent)}>)` : plain(label);
        for (const [key,label] of Object.entries(topics)) {
            const records = rows.filter(r=>r.topic===key);
            if (!records.length) continue;
            lines.push(`## ${label} · ${records.length}건`, '');
            for (const r of records) {
                lines.push(`### ${cite(r,r.title_ko || r.title)}`, '',
                    [r.date,regions[r.region]||r.region,r.agency,r.kind].map(plain).join(' · '), '');
                if (r.period) lines.push('실적 기간　'+plain(r.period),'');
                if (r.summary) lines.push(plain(r.summary),'');
                if (r.availability_pct!=null) lines.push('포집 설비 가용률 '+r.availability_pct+'%','');
                if (r.emissions_tCO2_GWh!=null) lines.push('배출 강도 '+r.emissions_tCO2_GWh+' tCO₂/GWh','');
                if (r.operating_note) lines.push(plain(r.operating_note),'');
                for (const permit of permitsOf(r)) lines.push(cite(permit,permitLabel(permit)),'');
            }
        }
        const filename=`ccus-ep-${month}-${region}-${topic}.md`;
        return `<a class="rm-link" data-month-draft download="${esc(filename)}" href="data:text/markdown;charset=utf-8,${encodeURIComponent(lines.join('\n'))}">월보 초안 내려받기 · ${rows.length}건 (.md)</a>`;
    };
    const results = (month,topic,region='all') => {
        const rows = data.sources.filter(r => (region==='all'||r.region===region) && (month==='all'||monthOf(r)===month) && (topic==='all'||topic===r.topic));
        const groups = new Map();
        for(const r of rows) {
            const key=monthOf(r);
            if(!groups.has(key)) groups.set(key,[]);
            groups.get(key).push(r);
        }
        return `<p class="rm-small rm-dim">자료 ${rows.length}건 · 발표와 실적 기간은 다를 수 있습니다.</p>` +
            draft(month,topic,region,rows) +
            [...groups].map(([key,group],i)=>`<details class="rm-refs" ${i===0?'open':''}><summary>${esc(key)} · ${group.length}건</summary>${group.map(source).join('')}</details>`).join('');
    };
    const library = () => {
        const months = [...new Set(data.sources.map(monthOf))];
        return `<div data-ccus-library>
            <label>국가·지역 <select data-region><option value="all">전체 지역</option>${Object.entries(regions).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select></label>
            <label>자료 기준 월 <select data-month><option value="all">전체 자료</option>${months.map(m=>`<option>${esc(m)}</option>`).join('')}</select></label>
            <label>주제 <select data-topic>${Object.entries(topics).map(([k,v])=>`<option value="${k}">${esc(v)}</option>`).join('')}</select></label>
            <div data-results aria-live="polite">${results('all','all')}</div></div>`;
    };
    const filter = e => {
        const root = e.target.closest('[data-ccus-library]');
        if (!root) return false;
        root.querySelector('[data-results]').innerHTML = results(root.querySelector('[data-month]').value,root.querySelector('[data-topic]').value,root.querySelector('[data-region]').value);
        return true;
    };
    const label = s => [s.name,s.unit].filter(Boolean).map(esc).join(' · ');
    const amt = v => v == null ? '미보고' : v.toFixed(5);
    const trend = rows => {
        const last = rows.at(-1);
        return `<details class="rm-refs">
        <summary>${esc(last[0])} 원유 ${amt(last[1])} 백만 Sm³ · 가스 ${amt(last[2])} 십억 Sm³</summary>
        <table class="rm-metrics"><thead><tr><th>기준월</th><th>원유<br>백만 Sm³</th><th>가스<br>십억 Sm³</th></tr></thead>
        <tbody>${[...rows].reverse().map(([m,o,g])=>`<tr><td>${esc(m)}</td><td>${amt(o)}</td><td>${amt(g)}</td></tr>`).join('')}</tbody></table>
        <p class="rm-small rm-dim">판매 가능 순생산량 · 원문 부호 유지 · 주입량과 별도</p></details>`;
    };
    const siteHtml = id => {
        const s = data?.sites[id];
        if (!s) return '';
        return `<section class="rm-ccus"><h4>${esc(s.theme)} · ${label(s)}</h4>
          ${s.monthly ? trend(s.monthly) : ''}
          ${window.ResourceStudy?.captureHistory(id)||''}
          ${data.sources.filter(r => s.refs.includes(r.id)).map(source).join('')}</section>`;
    };
    const menuHtml = () => {
        if (!data) return failed ? '<p class="rm-small">CCUS · E&amp;P 자료 수신 실패</p>' : '';
        const links = Object.entries(data.sites).map(([id,s]) =>
            `<p><button type="button" class="rm-link" data-rm-study="${esc(id)}">${esc(s.iso)} · ${label(s)}</button> <small>${esc(s.theme)}</small></p>`).join('');
        return `${data.areas?.length && window.ResourceStudy?'<button class="ec-filter" type="button" data-area-open>세계 탐사·저장 지도</button> <button class="ec-filter" type="button" data-field-open="NOR">노르웨이 전통 유·가스전</button> <button class="ec-filter" type="button" data-field-open="GBR">영국 유·가스전</button> <button class="ec-filter" type="button" data-field-open="AUS">호주 유·가스전</button> <button class="ec-filter" type="button" data-field-open="BRA">브라질 유·가스전</button> <button class="ec-filter" type="button" data-field-open="USA">미국 멕시코만 유·가스전</button> <button class="ec-filter" type="button" data-area-open="CCU">CCU · CO₂ 활용</button> <button class="ec-filter" type="button" data-link-open>CO₂와 유전의 연결</button>':''}
            <p class="rm-small"><a class="rm-link" href="/policy-ccus.html">정책 자료와 월보</a> · <a class="rm-link" href="/energy-carbon.html">탄소 감축 근거</a></p>
            <details class="rm-refs rm-ccus"><summary>CCUS · E&amp;P 연구 자료</summary>
            <h4>시설별 실적과 근거</h4>${links}
            <h4>기관 보고서 · 정책 · 속보</h4>${library()}
            <p class="rm-small rm-dim">국가 정책의 개별 시설 적용 여부는 별도 확인이 필요합니다.</p>
            </details>`;
    };
    window.ResourceMonitorCCUS = { load, install, source, menuHtml, siteHtml, library, filter, site:id=>data?.sites[id], areas:()=>data?.areas||[], ready:()=>!!data };
})();
