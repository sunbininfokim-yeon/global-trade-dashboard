import { escapeHtml as esc } from '../ui.js';

// Coordinates are lon/lat. Only the positions of the rectangular labels are
// screen coordinates. Never turn a regional anchor into a facility ID.
const labels = {
    walikale: [0, 93], masisi: [0, 198], minembwe: [0, 348],
    rutshuru: [1, 82], kabare: [1, 215], sange: [1, 360],
};
const project = ({ lon, lat }) => [(lon - 25) * 100, -lat * 100];
const pin = (x, y) => 'left:' + x / 7 + '%;top:' + y / 5 + '%';
const anchor = (country, f) => typeof f.anchor === 'string'
    ? country.sites.find((s) => s.key === f.anchor).point : f.anchor;

export function boundaries(geo, provinces) {
    const shapes = new Map([...(geo?.features || []), ...(provinces?.features || [])]
        .map((f) => [f.id || f.properties.code, f.geometry]));
    const colors = { COD: '#1a3042', UGA: '#233748', RWA: '#414055', BDI: '#31394b', 'CD-NK': '#205259', 'CD-SK': '#23465e' };
    const paths = Object.entries(colors).map(([key, color]) => {
        const g = shapes.get(key);
        if (!g) return '';
        const polygons = g.type === 'Polygon' ? [g.coordinates] : g.coordinates;
        const d = polygons.map(([ring]) => 'M' + ring.map(([x, y]) => ((x - 25) * 100).toFixed(1) + ',' + (-y * 100).toFixed(1)).join('L') + 'Z').join('');
        return `<path fill="${color}" d="${esc(d)}" stroke="#61768a" stroke-width="1.3"/>`;
    });
    return paths.join('');
}

export function board(country, sources, area, active, cite) {
    const visible = country.fronts.filter((f) => !area || area === f.area);
    const front = visible.find((f) => f.id === active) || visible[0];
    const lines = [], notes = [], points = [];
    for (const f of visible) {
        const [x, y] = project(anchor(country, f));
        const [right, top] = labels[f.id];
        const on = front === f;
        lines.push(`<path d="M${right ? 505 : 195} ${top} H${right ? 480 : 218} L${x} ${y}" stroke="${on ? '#ffaf7e' : '#abc2d3'}" stroke-width="${on ? 2.6 : 1.4}" fill="none"/>`);
        points.push(`<span class="af-dot ${on ? 'is-active' : ''}" style="${pin(x,y)}"></span>`);
        notes.push(`<button type="button" class="af-note ${right ? 'right' : 'left'}" style="top:${top/5}%" data-front="${esc(f.id)}" aria-pressed="${on}" aria-controls="af-detail"><b>${esc(f.title)}</b><span>${esc(f.issue)} ›</span></button>`);
    }
    const mines = country.sites.filter((s) => !area || s.area.startsWith(area));
    const pins = mines.map((site) => {
        const [x, y] = project(site.point);
        const label = site.name + ' · ' + site.point.label;
        return `<button type="button" data-mine="${esc(site.key)}" class="af-gem" style="${pin(x,y)}" title="${esc(label)}" aria-label="${esc(label)}">${site.key === 'lomera' ? '◇' : '◆'}</button>`;
    });
    const { sides, note, refs } = front.relation;
    const local = country.people.filter((p) => p.fronts.includes(front.id));
    return `<div class="af-board">
        <section>
            <div class="af-map">
                <svg viewBox="0 0 700 500" preserveAspectRatio="none" aria-hidden="true">
                    <g data-basemap></g>
                    <g class="af-place"><text x="282" y="52">북키부</text><text x="278" y="310">남키부</text>
                    <text x="429" y="271">르완다</text><text x="422" y="417">부룬디</text><text x="228" y="462">마니에마</text></g>
                    ${lines.join('')}
                </svg>
                ${points.join('')}${pins.join('')}${notes.join('')}
                <div class="af-key"><span>●</span> 분쟁 지역　<b>◆</b> 광산　<b>◇</b> 인근 마을</div>
            </div>
            <div class="af-pit-list">${mines.map((s) => `<button type="button" data-mine="${esc(s.key)}"><b>${s.key === 'lomera' ? '◇' : '◆'}</b> ${esc(s.name)} · ${esc(s.mineral.split('(')[0])}</button>`).join('')}</div>
            <small>점은 조사 지역과 광산 위치입니다. 선은 말풍선과 지명을 잇습니다.</small>
            <details class="af-geo"><summary>광산·지명 위치 출처</summary>
                ${mines.map((s) => `<p>${esc(s.name)} · ${esc(s.point.label)} · ${cite(s.point,sources)}</p>`).join('')}
                ${visible.filter((f) => typeof f.anchor !== 'string').map((f) => `<p>${esc(f.title)} · ${cite(f.anchor,sources)}</p>`).join('')}
            </details>
            <div class="af-local-actors"><h3 class="af-actor-heading">이 지역에서 누가 왜 싸우나?</h3>
            <small>이름을 눌러 이권·후원·규모와 인물의 직위, 근거 원문을 확인하세요.</small>
            ${front.actors.map((id,i) => actorCard(country, country.actors.find((a) => a.id === id), sources, cite, i === 0)).join('')}</div>
        </section>
        <aside id="af-detail" tabindex="-1" data-focus-front="${esc(front.id)}">
            <div class="af-meta"><span>${esc(front.area)}</span> ${esc(front.date)} 기록</div>
            <h2>${esc(front.title)} · ${esc(front.issue)}</h2>
            ${sides.length ? `<div class="af-vs"><b>${esc(sides[0])}</b><strong>VS</strong><b>${esc(sides[1])}</b></div>` : '<h4>직접 교전 당사자 미확인</h4>'}
            <p>${esc(note)}</p>
            <p class="af-update">${esc(front.update)}</p>
            ${front.id === 'sange' ? '<small>포격 보도 지역 · 상게 시가지 (2026.12.25) · 정확한 피격 지점 미확인</small>' : ''}
            <details><summary>분쟁 배경과 지역 공동체</summary><p>${esc(front.text)}</p></details>
            ${front.sites.map((key) => {
                const s = country.sites.find((s) => s.key === key);
                return `<button type="button" class="af-open" data-mine="${esc(key)}">${esc(s.name)} · ${esc(s.mineral)} 이권 →</button>`;
            }).join(' ')}
            ${local.length ? `<button type="button" class="af-roles" data-roster="${esc(front.id)}">관련 인물 · ${local.map((p) => esc(p.name)).join(', ')} →</button>` : ''}
            <button type="button" data-view="guide" class="af-open">처음 보세요? 주요 세력과 관계 보기 →</button>
            <details><summary>후원·협력 관계와 반론 보기</summary>${supportPanel(country,sources,cite)}</details>
            <h3>관련 기사 · 보고서</h3>
            <div class="af-reading">${cite({ refs: [...new Set([...refs, ...front.refs])] }, sources)}</div>
            <div data-watch></div>
        </aside>
    </div>`;
}

export function roster(country, sources, selected, cite) {
    const front = country.fronts?.find((f) => f.id === selected);
    const list = country.people.filter((p) => !front || p.fronts.includes(front.id));
    return `<section class="af-roster"><div class="af-controls"><h3>${esc(front?.title || (country.iso === 'COD' ? 'DRC · 르완다' : country.name))} 인물 이력</h3>
        ${front ? '<button type="button" data-roster="">전체 인물 보기</button>' : ''}</div>
        <small>날짜는 자료 기준입니다. 당시 직위와 겸직, 조직 이탈을 구분하며 현직이나 주민 전체의 지지를 추정하지 않습니다.</small>
        <div class="af-profiles">${list.map((p) => `<article><h3>${esc(p.name)}</h3><small>${esc(p.latin)}</small>
            ${p.roles.map((r) => `<div class="af-role"><div class="af-meta"><span>${esc(r.kind)}</span>${esc(r.asOf)}</div><p>${esc(r.role)}</p>${cite(r,sources)}</div>`).join('')}
            <div data-related="people" data-key="${esc(p.latin)}"></div>
            ${(country.fronts || []).filter((f) => p.fronts.includes(f.id)).map((f) => `<button type="button" class="af-open" data-front="${esc(f.id)}">${esc(f.title)} →</button>`).join(' ')}
        </article>`).join('')}</div></section>`;
}

const dimensions = {
    related: '관련 국가', sponsors: '지원·협력 단서', mines: '등록 광산', other_mines: '기타 채굴지',
    nearby: '지역 내 광업 언급', regions: '지역', actors: '세력', people: '주요 인물',
};
const coverage = { page: '웹 본문', rss: 'RSS 본문', preview: '일부 공개', title: '제목만' };

function articleHtml(watch, r, link) {
    const tags = Object.entries(dimensions).map(([group, label]) => {
        const matches = (r[group] || []).map((id) => {
            const bodyOnly = r.body_matches?.[group]?.includes(id) && !r.title_matches?.[group]?.includes(id);
            const denial = group === 'sponsors' && r.denials?.includes(id);
            const notes = group === 'related' ? r.contexts?.[id] || [] : [];
            const context = notes.length && notes[0] !== '언급' ? ' (' + notes.map(esc).join(' · ') + ')' : '';
            return `<span class="${bodyOnly ? 'af-body-hit' : ''}">${esc(watch.labels?.[group]?.[id] || id)}${context}${denial ? ' · 부인 언급' : ''}</span>`;
        });
        if (matches.length > 4 && group === 'related') {
            return `<details class="af-nations"><summary>관련 국가 ${matches.length}곳 · 맥락 보기</summary><small>${matches.join('<br>')}</small></details>`;
        }
        return matches.length ? `<small><b>${label}</b> ${matches.join(' · ')}</small>` : '';
    }).join('');
    return `<div class="af-match">
        <small>${esc(watch.sources[r.source].label)} · ${esc(r.date)} · ${coverage[r.body] || '제목만'}${r.translation === 'machine' ? ' · 자동 번역' : ''}</small>
        <p>${link(r.url, r.title_ko || r.title)}</p>
        ${tags}
        ${r.title_ko ? `<details><summary>원제목 보기</summary><small>${esc(r.title)}</small></details>` : ''}
    </div>`;
}

export function relatedHtml(watch, group, key, link) {
    if (!watch?.labels) return '';
    const id = group === 'sponsors' ? Object.keys(watch.labels.sponsors).find((k) => watch.labels.sponsors[k] === key) : key;
    if (!id || !watch.labels[group]?.[id]) return '';
    const items = watch.items.filter((r) => r[group]?.includes(id));
    const mentions = group === 'sponsors'
        ? watch.items.filter((r) => r.related?.includes(id) && !r.sponsors?.includes(id)) : [];
    const other = mentions.length ? `<details class="af-related">
        <summary>${esc(watch.labels.related[id])} 관련 기사 ${mentions.length}건 더 보기</summary>
        <small>국가·국적만 등장하거나 외교와 우려 표명 등 다른 맥락에서 언급된 보도입니다.</small>
        ${mentions.map((r) => articleHtml(watch, r, link)).join('')}</details>` : '';
    if (!items.length) return group === 'nearby' ? '' : `<small>최근 45일 · ${dimensions[group]} 일치 기사 없음</small>${other}`;
    return `<details class="af-related"><summary>관련 기사 ${items.length}건 · ${dimensions[group]}</summary>
        <small>자동 선별 · ${group === 'sponsors' ? '지원 방향과 사실 여부는 원문 확인 필요' : group === 'nearby' ? '같은 지역의 광업 보도입니다. 해당 광산과의 연관성은 확인이 필요합니다.' : '민트색은 본문에서만 찾은 이름'}</small>
        ${items.map((r) => articleHtml(watch, r, link)).join('')}</details>${other}`;
}

export function watchHtml(watch, focus, link, country, filter = '', mine = '', diplomacy = false, stance = '') {
    if (watch === undefined) return '<small>수집 결과 확인 중…</small>';
    if (!watch) return '<small>자동 수집 자료를 불러오지 못했습니다. 검토된 원문은 계속 열 수 있습니다.</small>';
    const scope = watch.items.filter((i) => (!focus || i.fronts.includes(focus)) && (!mine || i.mines?.includes(mine))
        && (!diplomacy || i.related?.length || i.sponsors?.length));
    const [group, key] = filter.split(':');
    const subset = filter ? scope.filter((r) => r[group]?.includes(key)) : scope;
    const contexts = (r) => group === 'related' ? r.contexts?.[key] || [] : Object.values(r.contexts || {}).flat();
    const choices = [...new Set(subset.flatMap(contexts))].filter((kind) => kind !== '언급');
    const rows = stance ? subset.filter((r) => contexts(r).includes(stance)) : subset;
    const roles = choices.map((kind) => {
        const n = subset.filter((r) => contexts(r).includes(kind)).length;
        return `<option value="${esc(kind)}"${kind === stance ? ' selected' : ''}>${esc(kind)} (${n})</option>`;
    }).join('');
    const options = Object.entries(dimensions).map(([type, label]) => {
        if (diplomacy && !['related', 'sponsors'].includes(type)) return '';
        const entries = Object.entries(watch.labels?.[type] || {}).map(([id, name]) => {
            const count = scope.filter((r) => r[type]?.includes(id)).length;
            const value = type + ':' + id;
            return count ? `<option value="${esc(value)}"${filter === value ? ' selected' : ''}>${esc(name)} (${count})</option>` : '';
        }).join('');
        return entries ? `<optgroup label="${label}">${entries}</optgroup>` : '';
    }).join('');
    const status = { ok: '정상', failed: '실패', stale: '최신 글 10일 경과' };
    const sources = Object.values(watch.sources);
    const delayed = sources.filter((s) => s.status !== 'ok').length;
    const stale = Date.now() - Date.parse(watch.checked) > 86400000;
    return `<section class="af-inbox"><h4>${diplomacy ? '관련 국가와 지원 보도' : mine ? '광산명 직접 일치' : focus ? '지역명 일치' : esc(country?.name || 'DRC') + ' 전체'} · 검토 후보 ${rows.length}건</h4>
        ${options ? `<select data-entity aria-label="기사 연결 대상"><option value="">모든 기사 · ${scope.length}건</option>${options}</select>` : ''}
        ${roles && (diplomacy || group === 'related') ? `<select data-stance aria-label="관련 국가 언급 맥락"><option value="">모든 맥락</option>${roles}</select>` : ''}
        <small><span class="af-body-hit">민트색</span>은 본문에서만 찾은 이름입니다. 관련 국가는 국적과 배경 설명까지 포함합니다. 자동 분류한 문맥만으로 정부 입장이나 지원을 확정할 수 없습니다.</small>
        ${group === 'related' ? `<small class="af-filter-note">${esc(watch.labels.related[key])} · ${esc(stance || '모든 맥락')} · ${rows.length}건</small>` : ''}
        ${rows.map((r) => articleHtml(watch, r, link)).join('')}
        <details><summary>${esc(watch.checked.slice(0,16).replace('T',' '))} UTC · ${stale ? '갱신 지연 · ' : ''}수집 경로 ${sources.length}개 중 주의 ${delayed}개</summary>
        ${sources.map((s) => `<p>${link(s.url, s.label)} · ${esc(status[s.status])} · 목록 최신일 ${esc(s.latest || '미상')}</p>`).join('')}</details>
        ${focus || mine ? '<button type="button" class="af-open" data-view="news" data-all-news>전체 수집 후보 보기 →</button>' : ''}
    </section>`;
}

// An actor's background is not an assertion about any individual's ethnicity.
function actorCard(country, actor, sources, cite, opened) {
    const people = actor.leaders.map((name) => country.people.find((p) => p.latin === name));
    const fields = [
        ['공동체·구성', actor.base], ['왜 싸우나', actor.why],
        ['무엇이 걸렸나', actor.stake], ['후원·협력', actor.support],
        ['규모 · ' + actor.asOf, actor.size],
    ];
    return `<details class="af-actor" ${opened ? 'open' : ''}>
        <summary><b>${esc(actor.name)}</b><small>${esc(actor.who)}</small></summary>
        <dl>${fields.map(([key,text]) => `<dt>${esc(key)}</dt><dd>${esc(text)}</dd>`).join('')}</dl>
        <h4>주요 인물 · 당시 직위</h4>
        ${people.length ? '' : '<small>확인된 현직 지휘관 자료 없음</small>'}
        ${people.map((p) => `<div class="af-role"><b>${esc(p.name)}</b> <small>${esc(p.latin)}</small>
            ${p.roles.map((r) => `<p>${esc(r.asOf)} · ${esc(r.role)}</p><footer>${cite(r,sources)}</footer>`).join('')}</div>`).join('')}
        <footer><b>근거 원문</b> · ${cite(actor,sources)}</footer>
        <div data-related="actors" data-key="${esc(actor.id)}"></div>
    </details>`;
}

export function primer(sources, cite) {
    return `<section class="af-primer">
        <h3>콩고 동부, 왜 여러 나라가 함께 싸울까?</h3>
        <p>콩고 정부군은 동부 도시를 차지한 반군 ‘3월 23일 운동(M23)’과 싸웁니다. 이웃 르완다는 콩고에 있는 ‘르완다해방민주군(FDLR)’을 위협으로 보고 M23을 지원했습니다. M23은 광물에 세금을 매겨 전쟁 자금을 마련했습니다.</p>
        <footer>${cite({refs:['acssM23','unscr','tax']},sources)}</footer>
    </section>`;
}

export function guide(country, sources, cite, print = false) {
    const cases = [
        ['북키부 · 왜 네 세력이 얽혔을까?', [
            ['콩고 정부군','대립','M23 반군'], ['르완다군','지원 →','M23 반군'],
            ['르완다군','대립','르완다해방민주군'], ['일부 콩고군','지원 이력 →','르완다해방민주군'],
        ], '콩고에 있는 두 무장조직은 서로 다른 정부에 맞섭니다. 르완다해방민주군은 약자로 FDLR입니다.', ['unscr','rut','fdlr26']],
        ['남키부 · 고원 마을을 둘러싼 충돌', [
            ['M23 반군','협력','트위르와네호'], ['콩고군','협력','와잘렌도·부룬디군'], ['콩고군','대립','트위르와네호'],
        ], '마을과 통행로가 쟁점입니다. 고원의 싸움을 인근 금광 점거로 단정할 수 없습니다.', ['high26','highland']],
        ['이투리 · 금광 지대에서 바뀐 소속', [
            ['자이르 민병대','과거 충돌','콩고개발협동조합'], ['자이르 일부','이동 →','CRP 반군'], ['CRP 반군','대립','콩고 정부군'],
        ], '2025년 자이르 지도자가 사망한 뒤 일부 대원이 CRP로 옮겼습니다. CRP가 M23 지지를 밝혔지만 공식 협력은 확인되지 않았습니다.', ['ituriHRW','ituri26','ituriGold']],
    ];
    return `<section class="af-guide">${primer(sources,cite)}
        <h3>한눈에 보는 대립과 협력</h3>
        <div class="af-networks">${cases.map(([title,lines,note,refs],i) => `<article id="af-case-${i}">${contextMap(country,i)}<h4>${esc(title)}</h4>
            ${lines.map(([a,rel,b]) => `<div class="af-edge"><b>${esc(a)}</b><span class="${/대립|충돌/.test(rel) ? 'opposed' : ''}">${esc(rel)}</span><b>${esc(b)}</b></div>`).join('')}
            <p>${esc(note)}</p><footer>${cite({refs},sources)}</footer></article>`).join('')}</div>
        <h3>주요 세력 ${country.actors.length}곳 · ${print ? '조직별 해설' : '이름을 눌러 펼치기'}</h3>
        <small>규모는 출처별 당시 추정입니다. 연합과 그 구성원, 특정 작전 투입 병력을 합산하지 마세요. 공동체 전체를 무장조직과 동일시할 수 없습니다.</small>
        <div class="af-cards">${country.actors.map((a,i) => actorCard(country,a,sources,cite,print || i === 0)).join('')}</div>
    </section>`;
}

const regions = [
    ['북키부', '마시시 · 루추루 · 왈리칼레', 'M23 반군과 친정부 민병대', 'masisi'],
    ['남키부', '미넴브웨 · 상게 · 카바레', '고원 무장조직과 콩고군', 'minembwe'],
    ['이투리', '주구 일대', 'CRP 반군과 콩고군 · 금광 이권', 'ituri'],
];

const djugu = { lon:30.50384, lat:1.91525 };
const contextMap = (country, i) => {
    const [name,towns,,front] = regions[i];
    const markers = i === 2 ? [djugu] : country.fronts.filter((f) => f.area === name).map((f) => anchor(country,f));
    return `<div class="af-context-map">
        <svg viewBox="11 -6 22 20" role="img" aria-label="콩고민주공화국 내 ${name} 위치"><g data-country-map></g>
        <text x="15" y="4.5" font-size="1.3" fill="#b6ccdf">콩고민주공화국</text>
        ${markers.map(({lon,lat}) => `<circle cx="${lon}" cy="${-lat}" r=".43" fill="#ffb17e" stroke="#442522" stroke-width=".13"/>`).join('')}</svg>
        <div><b>● ${name}</b><small>${towns}</small>
        ${i === 2 ? '<a href="https://mapcarta.com/12779878" target="_blank" rel="noopener noreferrer">주구 위치 출처 ↗</a>' : `<button class="af-open" type="button" data-front="${front}">상세 지도 →</button>`}</div></div>`;
};

export function continent(country, countries) {
    const regional = countries.filter((c) => c.regional);
    const spots = [
        ['MLI','말리','사디올라 · 모릴라','금광 운송차·장비 피습',-11.64239,13.87032,0,-20,''],
        ['BFA','부르키나파소','붕구 · 수보','금광 노동자·채굴지 피습',1.4088,11.99802,0,-2,''],
        ...[2,0,1].map((i,j) => {
            const [name,towns,issue,id] = regions[i];
            const p = i === 2 ? djugu : anchor(country,country.fronts.find((f) => f.id === id));
            return ['COD','콩고민주공화국 · '+name,towns,issue,p.lon,p.lat,1,[-15,0,15][j],id];
        }),
        ...regional.map((c) => {
            const p = c.sites[0].point;
            return [c.iso,c.name,c.regional.title,c.regional.line,p.lon,p.lat,1,c.iso === 'SDN' ? -30 : 30,''];
        }),
    ];
    const lines = spots.map(([,,,,x,y,side,top],i) => `<path d="M${x} ${-y} L${side?41:-14} ${top} H${side?46:-18}" fill="none" stroke="#86abba" stroke-width=".18"/>
        <circle cx="${x}" cy="${-y}" r=".64" stroke="#472824" stroke-width=".2" fill="#ffb080"/>
        <text x="${side?41:-14}" y="${top-1}" text-anchor="middle" font-size="2" fill="#ffc993">${i+1}</text>`).join('');
    return `<div class="af-wrap af-atlas"><header><h1>아프리카 분쟁 <span>광산과 세력 관계</span></h1><small>조사한 ${countries.length}개국 · ${spots.length}개 권역</small></header>
        <p>말풍선을 누르면 분쟁 당사자와 이권, 근거 자료를 볼 수 있습니다.</p>
        <div class="af-continent"><svg viewBox="-48 -40 126 80" aria-label="아프리카 분쟁 조사 지역">
        <g data-africa-map></g>${lines}</svg>
        ${spots.map(([iso,title,towns,issue,,,side,top,key],i) => `<button type="button" class="af-note ${side?'right':'left'}" style="top:${50+top*1.25}%" data-region="${esc(iso)}" data-key="${esc(key)}">
        <b>${i+1} · ${esc(title)}</b><span>${esc(towns)}</span><strong>${esc(issue)} ›</strong></button>`).join('')}</div>
        <small>주황색 점은 조사 권역의 대표 지점입니다. 말리와 부르키나파소는 각각 사디올라와 붕구 광산을 기준으로 표시했습니다. 확인된 전투 좌표나 점령선은 표시하지 않습니다.</small></div>`;
}

export function supportPanel(country, sources, cite) {
    return `<section class="af-support">
        <h3>누가 누구를 지원하나?</h3>
        <small>화살표는 지원 방향입니다. 지역 차원의 지원과 개별 광산 공격의 책임을 구분했습니다.</small>
        ${country.support.map((r) => `<article>
            <div class="af-meta"><span>${esc(r.kind)}</span><time>${esc(r.date)}</time></div>
            <h4>${esc(r.provider)} <em>${r.disputed ? '⇢' : '→'}</em> ${esc(r.recipient)}${r.disputed ? ' · 지원 의혹' : ''}</h4>
            <p>${esc(r.text)}</p><footer>${cite(r, sources)}</footer>
            <div data-related="sponsors" data-key="${esc(r.provider)}"></div>
        </article>`).join('')}
    </section>`;
}

export function regionalDesk(country, sources, cite) {
    const r = country.regional;
    return `<div class="af-regional">
        <section>
            <div class="af-meta"><span>${esc(country.region)}</span>${esc(r.line)}</div>
            <h2>${esc(r.title)}</h2>
            <div class="af-vs"><b>${esc(r.sides[0])}</b><strong>VS</strong><b>${esc(r.sides[1])}</b></div>
            <p>${esc(country.summary)}</p>
            <div class="af-locality">
                <svg viewBox="${esc(r.box)}" aria-label="${esc(r.title)} 위치도" role="img">
                    <g data-nation></g>
                    <g data-province></g>
                    ${country.sites.map(({point}) => `<circle cx="${point.lon}" cy="${-point.lat}" r=".21" fill="#ffb779" stroke="#211705" stroke-width=".06"/>`).join('')}
                </svg>
                <div>${country.sites.map((s) => `<article><button type="button" class="af-open" data-mine="${esc(s.key)}">${esc(s.name)} · ${esc(s.mineral)} →</button>
                    <small>${esc(s.point.label)}</small>${cite(s.point,sources)}</article>`).join('')}</div>
            </div>
            <small>주황색 점은 위치 참고용입니다. 교전 지점과 광산 위치가 다를 수 있습니다.</small>
            ${country.sites.map((s) => `<article class="af-evidence"><div class="af-meta"><span>${esc(s.assessment.kind)}</span>${esc(s.assessment.date)}</div>
                <h4>${esc(s.name)} · ${esc(s.assessment.actor)}</h4><p>${esc(s.assessment.text)}</p>
                <footer>${cite(s.assessment,sources)}</footer>
                <div data-related="regions" data-key="${esc(s.key)}"></div>
                <div data-related="mines" data-key="${esc(s.key)}"></div>
                <div data-related="nearby" data-key="${esc(s.key)}"></div>
                <button type="button" class="af-open" data-records="${esc(s.key)}">사건 기록 보기 →</button>
            </article>`).join('')}
            <h3>주요 세력과 지휘부</h3>
            ${country.actors.map((a) => actorCard(country,a,sources,cite,false)).join('')}
        </section>
        <aside>${supportPanel(country,sources,cite)}<div data-watch></div></aside>
    </div>`;
}
