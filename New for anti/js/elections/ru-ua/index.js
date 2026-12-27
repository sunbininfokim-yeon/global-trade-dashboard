// Integrate overlap along latitude strips (~550 m), weighting by parallel length.
// Merge intervals before summing, so overlapping polygons never double count.
export function strips(polygons) {
    const rows = new Map();
    for (const polygon of polygons) {
        const crossings = new Map();
        for (const ring of polygon) {
            for (let i=1; i<ring.length; i++) {
                const [x,y] = ring[i-1], [u,v] = ring[i];
                for (let j=Math.ceil(Math.min(y,v)*200); j<Math.max(y,v)*200; j++) {
                    if (!crossings.has(j)) crossings.set(j,[]);
                    crossings.get(j).push(x+(u-x)*(j/200-y)/(v-y));
                }
            }
        }
        for (const [j,xs] of crossings) {
            xs.sort((a,b)=>a-b);
            if (!rows.has(j)) rows.set(j,[]);
            for (let k=1;k<xs.length;k+=2) rows.get(j).push([xs[k-1],xs[k]]);
        }
    }
    for (const [j,ranges] of rows) {
        const merged=[];
        for (const pair of ranges.sort((a,b)=>a[0]-b[0])) {
            const prev=merged.at(-1);
            if (!prev || prev[1]<pair[0]) merged.push(pair);
            else prev[1]=Math.max(prev[1],pair[1]);
        }
        rows.set(j,merged);
    }
    return rows;
}

export function overlapShare(region, occupied) {
    let total=0, part=0;
    for (const [j,ranges] of region) {
        const weight=Math.cos(j*Math.PI/36000);
        for (const [a,b] of ranges) {
            total+=(b-a)*weight;
            for (const [c,d] of occupied.get(j)||[]) {
                part+=Math.max(0,Math.min(b,d)-Math.max(a,c))*weight;
            }
        }
    }
    return total ? 100*part/total : null;
}

// Compare broad bands, not a route or a survey. Only retain occupation
// edges with Ukrainian land on both sides and a change in control.
function contains(rows, x, y) {
    return rows.get(Math.round(y*200))?.some(([a,b])=>a<=x && x<=b) || false;
}
export function contactSamples(land, polygons) {
    const occupied=strips(polygons), samples=[];
    for (const poly of polygons) for (const ring of poly) {
        for (let i=1;i<ring.length;i++) {
            const [x,y]=ring[i-1], [u,v]=ring[i];
            const scale=111.2*Math.cos(y*Math.PI/180);
            const dx=(u-x)*scale, dy=(v-y)*111.2, len=Math.hypot(dx,dy);
            if (!len) continue;
            const n=Math.ceil(len/2);
            const ox=4*dy/len/scale, oy=-4*dx/len/111.2;
            for(let k=0;k<n;k++) {
                const a=x+(u-x)*(k+.5)/n, b=y+(v-y)*(k+.5)/n;
                if (contains(land,a+ox,b+oy) && contains(land,a-ox,b-oy) &&
                    contains(occupied,a+ox,b+oy)!==contains(occupied,a-ox,b-oy)) samples.push([a,b]);
            }
        }
    }
    return samples;
}
export function km([x,y],[u,v]) {
    const rad=Math.PI/180;
    return 12742*Math.asin(Math.hypot(Math.sin((v-y)*rad/2),
        Math.sqrt(Math.cos(y*rad)*Math.cos(v*rad))*Math.sin((u-x)*rad/2)));
}
const bands=[25,50,100,200];
function band(d) {
    if (!Number.isFinite(d)) return '미확인';
    const limit=bands.find(b=>d<=b);
    return limit ? limit+'㎞ 이내' : '200㎞ 초과';
}
const cargoNames={'Mineral Products':'광물성 제품','Vegetable Products':'식물성 제품','Metals':'금속',
    'Chemical & Allied Industries':'화학제품','Machinery & Electrical Equipment':'기계·전기',
    'Prepared Foodstuffs & Beverages':'가공식품·음료','Plastics, Rubber, Leather':'플라스틱·고무·가죽'};
const ownerText=m=>m.owners.map(([n,p])=>esc(n)+(p!=null?' '+fmt(p)+'%':'')).join(' · ')||'미확인';

const fmt = n => n.toLocaleString('ko-KR', { maximumFractionDigits: 2 });
const esc = s => String(s).replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;').replaceAll('"', '&quot;');
const country = id => id.startsWith('RU') ? '러시아' : '우크라이나';
const labels = { housing:'주택 피해', damage:'전체 피해액', mines:'광산·원료', sown:'농경지', rights:'소유·투자' };
const status = { operating:'가동 기록', closed:'폐광', shut_in:'가동 중단', development:'개발', unknown:'미확인' };
const mineral = { coal:'석탄', iron_ore:'철광석' };
const ha = k => fmt(k * 1000) + ' ha';
const usd = n => n ? fmt(n * 10) + '억 달러' : '0억 달러¹';
const houses = n => n == null ? '자료 없음' : n ? '약 ' + fmt(n) + '동' : '반올림 0';
const shades = {
    housing:['#324556','#695041','#a9673c','#d58241','#ed5342'],
    damage:['#324556','#695041','#a9673c','#d58241','#ed5342'],
    sown:['#243e43','#255f54','#318271','#46ad87','#79d89e'],
    mines:['#233447','#29527a','#346999','#408cc1','#4aaacc'],
    rights:['#28394a','#605494','#806cc0','#9980db','#a98bee']
};

export function mortar(area, loss) {
    if (!Number.isFinite(area) || !Number.isFinite(loss) || area <= 0 || area > 1e9 || loss < 0 || loss > 100) return null;
    return [1.35, 1.25].map(coverage => Math.ceil(area * (1 + loss / 100) / coverage));
}

// Display at regional scale. Draw geographic boundaries and the occupation estimate independently.
const project = ([lon,lat]) => [Math.round((lon-21.5)*360)/10, Math.round((54-lat)*550)/10];
const path = polygons => polygons.flatMap(p => p.map(ring => 'M' + ring.map(project).join('L') + 'Z')).join('');
const anchors = {
    'UA-14':[37.67,48.98], 'UA-63':[36.43,49.5], 'UA-65':[33.55,46.65], 'UA-23':[35.9,47.2],
    'UA-09':[39.14,49.02], 'UA-12':[34.9,48.3], 'UA-51':[29.92,47.25], 'UA-30':[30.54,50.45],
    'UA-35':[32,48.44], 'UA-53':[33.78,49.65], 'UA-46':[24,49.66], 'UA-43':[34.4,45.25],
    'UA-59':[34.12,51.1], 'UA-74':[31.9,51.5], 'UA-61':[25.6,49.2], 'UA-48':[31.84,47.28],
    'RU-BEL':[37.35,50.64], 'RU-KRS':[36.12,51.76], 'RU-ROS':[41.4,48.1],
    'RU-BRY':[33.6,52.95], 'RU-VOR':[40.3,51.05], 'RU-KDA':[39.5,45.48]
};

export function validFrame(doc, stamp) {
    const g = doc?.features?.[0]?.geometry;
    const polys = g?.coordinates;
    return doc?.name === 'deepstatemap_data_' + stamp && doc.features.length === 1 &&
        g?.type === 'MultiPolygon' && validPolygons(polys);
}

function validPolygons(polys) {
    return Array.isArray(polys) && polys.length > 0 &&
        polys.every(p => Array.isArray(p) && p.length && p.every(r => Array.isArray(r) && r.length >= 4 &&
            r.every(pt => Array.isArray(pt) && Number.isFinite(pt[0]) && Number.isFinite(pt[1]) &&
                pt[0]>20 && pt[0]<45 && pt[1]>42 && pt[1]<55)));
}

// Use only explicitly classified areas. Ignore point, line and other territory layers.
export function deepFrame(doc) {
    if (!Number.isSafeInteger(doc?.id) || !Array.isArray(doc.map?.features)) return null;
    const time = doc.id * 1000;
    if (time < Date.UTC(2024,6) || time > Date.now()+60000) return null;
    const date = new Date(time).toISOString().slice(0,10);
    const occupied = [], grey = [];
    const included = ['geoJSON.status.occupied','geoJSON.territories.crimea','geoJSON.territories.ordlo','geoJSON.territories.tuzla'];
    for (const f of doc.map.features) {
        const key = f.properties?.name?.split('///').at(-1).trim();
        const target = key==='geoJSON.status.unknown' ? grey : included.includes(key) ? occupied : null;
        if (!target || !['Polygon','MultiPolygon'].includes(f.geometry?.type)) continue;
        const g = f.geometry;
        target.push(...(g.type==='Polygon' ? [g.coordinates] : g.coordinates));
    }
    if (![occupied,grey].every(validPolygons)) return null;
    return [date,occupied,grey];
}

async function newerFrame(last) {
    try {
        const latest = await fetch('https://deepstatemap.live/api/history/last', {
            signal:AbortSignal.timeout(6500), referrerPolicy:'no-referrer', cache:'no-store'
        });
        const snapshot = latest.ok && deepFrame(await latest.json());
        if (snapshot && snapshot[0]>=last) return snapshot;
    } catch {
        // The mirror archive contains only the occupied layer.
    }
    for (let i=0; i<4; i++) {
        const date = new Date(Date.now()-86400000*i).toISOString().slice(0,10);
        if (date <= last) break;
        const stamp = date.replaceAll('-', '');
        const res = await fetch('https://raw.githubusercontent.com/cyterat/deepstate-map-data/main/data/deepstatemap_data_' + stamp + '.geojson',
            { signal: AbortSignal.timeout(6500), referrerPolicy:'no-referrer' });
        if (res.status === 404) continue;
        if (!res.ok) throw Error('source unavailable');
        const doc = await res.json();
        if (!validFrame(doc, stamp)) throw Error('unexpected geometry');
        return [date, doc.features[0].geometry.coordinates];
    }
}

export async function mountStudy(root, embedded) {
    if (!embedded && !document.querySelector('#ru-style')) {
        const css = document.createElement('link');
        css.id = 'ru-style';
        css.rel = 'stylesheet';
        css.href = new URL('./style.css', import.meta.url);
        document.head.append(css);
    }
    const [study, map] = embedded || await Promise.all(['study','map'].map(async key => {
        const res = await fetch('/public/data/ru_ua_' + key + '_v1.json');
        if (!res.ok) throw Error(key);
        return res.json();
    }));
    if (!root.isConnected) return;
    const { regions, mines, ports, frames, grey } = map;
    const { talks } = study;
    const { housing, damage, sown, rights, assets, leased, reports, sources } = study;
    const dates = Object.keys(frames).sort();
    const ids = Object.keys(regions).sort((a,b)=>Number(a==='UA-30')-Number(b==='UA-30'));
    const name = id => regions[id]?.name || '우크라이나 전국';
    const byName = (a,b) => name(a).localeCompare(name(b),'ko');
    const local = id => mines.filter(m => m.region === id);
    const records = (rows,id) => rows.filter(([code]) => code === id);
    const links = (...keys) => keys.map(k => '<a target="_blank" rel="noopener noreferrer" href="' + esc(sources[k][1]) + '">' + esc(sources[k][0]) + ' ↗</a>').join(' ');
    const jump = (id, text, mode='') => `<button data-region="${id}" data-mode="${mode}">${text}</button>`;
    const paths = Object.fromEntries(ids.map(id => [id,path(regions[id].geometry)]));
    let id = 'UA-14', mode = 'housing', frame = dates.length - 1, checked = false;
    const $ = s => root.querySelector(s);
    const note = ([date,title,body,...refs]) => `<article><small>${date}</small><h3>${title}</h3><p>${body}</p>${links(...refs)}</article>`;
    const colors={operating:'#52e5ac',shut_in:'#ffbd47',closed:'#a0a9bc',development:'#cc9fff',unknown:'#ffffff'};
    const flag=m=>`<span style="color:${colors[m.status]}">● ${status[m.status]}</span>`;
    root.innerHTML = `<div class="ru-wrap">
      <div class="ru-head"><div><small>정치　/　러-우 전쟁</small><h1>전선 인근 건축·토목 피해와 광산 투자</h1></div>
        <div class="ru-links">${jump('RU-BEL','벨고로드')}${jump('RU-KRS','쿠르스크')}${jump('RU-ROS','로스토프')}${jump('UA-14','도네츠크')}${jump('UA-63','하르키우')}</div>
      </div>
      <div class="ru-top">
        <div>러시아 · 벨고로드 주택 피해<strong>5.5만 호 초과</strong>약 5만 호 복구 발표 · 2026년 상반기 ${links('belGov')}</div>
        <div>러시아 · 쿠르스크 멸실 인정 면적<strong>50.7만 ㎡</strong>승인 명부 7,585호 · 2025년 초 ${links('krsFloor')}</div>
        <div>우크라이나 · 주택 직접 피해<strong>611억 달러</strong>주택 재고의 약 14% 피해 · 2025년 말 ${links('rdna')}</div>
      </div>
      <details class="ru-talks">
        <summary><b>휴전 조건</b>　${talks.headline} <small>${talks.asOf} 확인</small></summary>
        <div><h3>합의된 일정</h3><p>${talks.schedule} ${links('pauses','agreed')}</p>
        <p>아래는 각국의 공개 입장입니다. 연휴 휴전 합의에 영토 양도나 장기 종전 조건이 포함됐다는 근거는 없습니다.</p>
        <div class="ru-sides">${talks.sides.map(([side,rows])=>`<div><h2>${side}</h2>${rows.map(note).join('')}</div>`).join('')}</div>
        <p>단기 휴전으로 현장 접근과 수출 허가가 보장되지는 않습니다. 실제 발주와 복구 착수는 별도로 확인하세요.</p></div>
      </details>
      <div class="ru-toolbar"><div class="ru-modes">${Object.entries(labels).map(([k,v])=>`<button data-tab="${k}">${v}</button>`).join('')}</div>
        <select aria-label="지역 선택">${['RU','UA'].map(c=>`<optgroup label="${country(c)}">${ids.filter(i=>i.startsWith(c)).sort(byName).map(i=>`<option value="${i}">${name(i)}</option>`).join('')}</optgroup>`).join('')}</select>
      </div>
      <div class="ru-grid">
        <div class="ru-map ru-card">
          <div class="ru-caption"><b></b><div class="ru-links"><button data-zoom aria-pressed="false">동부 확대</button><button data-focus aria-pressed="false">선택 지역 확대</button></div></div>
          <div class="ru-date">
            <label><input type="checkbox" data-front checked> 전선 변화</label>
            <label><input type="checkbox" data-grey checked> 회색지대</label>
            <button data-prev aria-label="이전 관측">‹</button><input type="range" min="0" aria-label="점령 추정 범위 관측일"><button data-next aria-label="다음 관측">›</button>
            <output></output>
          </div>
          <div class="ru-trend" hidden>
            <div class="ru-tools"><button data-play>▶ 재생</button><label>비교 기준 <select data-base><option value="prev">직전 관측</option></select></label><button data-latest>최신</button></div>
            <b data-summary></b><strong data-change></strong>
            <div class="ru-plot"></div>
            <div class="ru-axis"><span data-first></span><span data-limits></span><span data-last></span></div>
            <div class="ru-key"><b>■ 점령 추정 범위 확대</b>　<b>■ 축소</b>　빗금은 선택일 범위</div>
          </div>
          <div class="ru-layers">
            <label><input type="checkbox" data-mines checked> 광산 ${mines.length}</label>
            <label><input type="checkbox" data-ports checked> 항만 ${ports.length}</label>
            <label>전선 인근 <select data-radius>${[25,50,100,200].map(x=>`<option value="${x}" ${x===100?'selected':''}>${x}㎞</option>`).join('')}<option value="Infinity">전체</option></select></label>
            <select data-state aria-label="광산 상태"><option value="">모든 상태</option>${Object.entries(status).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')}</select>
            <select data-pick aria-label="광산 또는 항만 선택"><option value="">시설 찾기</option>${[mines,ports].map((arr,i)=>`<optgroup label="${i?'항만':'광산'}">${[...arr].sort((a,b)=>a.name.localeCompare(b.name,'ko')).map(f=>`<option value="${f.id}">${esc(f.name)} · ${name(f.region)}</option>`).join('')}</optgroup>`).join('')}</select>
          </div>
          <div class="ru-pin-key"><b data-near></b><span style="color:#57dbff">◆ 항만</span>${Object.keys(status).map(k=>flag({status:k})).join('')}</div>
          <svg viewBox="0 0 840 580" aria-label="우크라이나와 러시아 접경 주 지도">
            <defs><pattern id="ru-hatch" patternUnits="userSpaceOnUse" width="7" height="7" patternTransform="rotate(35)"><path d="M0 0V7" stroke="#b7d9ff" stroke-width="3"/></pattern>
            <clipPath id="ru-ua-clip">${ids.filter(i=>i.startsWith('UA')).map(i=>`<path d="${paths[i]}"/>`).join('')}</clipPath></defs>
            <g class="ru-regions"></g><g class="ru-front" clip-path="url(#ru-ua-clip)"></g><g class="ru-grey"></g><g class="ru-labels"></g><g class="ru-sites"></g>
          </svg>
          <div class="ru-legend"></div><p class="ru-hint">광산 ● 또는 항만 ◆을 눌러 상세 보기　·　지역을 누르면 아래 두 표도 바뀝니다.</p>
          <div class="ru-note"><span data-grey-info></span> 흐린 점은 거리 밖 광산입니다. 항만은 거리와 관계없이 표시합니다. 그래프를 누르면 전선·회색지대와 거리만 바뀝니다. 거리는 양쪽이 우크라이나 육지인 통제 추정 경계 기준이며 해안·국경 부근은 누락될 수 있습니다. <span data-check></span> ${links('deep','front')}</div>
          <details class="ru-sources"><summary>전선과 건물 피해를 교차 확인할 자료</summary>
            <p>${links('bbg')} 핀란드 연구진이 공개정보와 상업 위성영상 등으로 분석한 전선·점령 범위</p>
            <p>${links('acled')} 러시아 접경을 포함한 지역별 교전·폭발 사건과 날짜. 사건 수와 파괴 동수는 다릅니다.</p>
            <p>${links('unosat')} 하르키우 건물 위성 판독과 파괴 등급. 영상 촬영일과 관측 한계를 확인하세요.</p>
            <p>위 세 자료는 대조용입니다. 지도 경계는 DeepState를 사용하며 cyterat은 같은 자료의 월별 보관본입니다.</p>
          </details>
        </div>
        <div class="ru-detail ru-card" aria-live="polite"></div>
      </div>
      <div class="ru-pair"><section class="ru-works ru-card"></section><section class="ru-capital ru-card"></section></div>
      <div class="ru-calc ru-card">
        <div><h2>미장용 레미탈 소요량</h2><p>한일 일반미장용 · 두께 18㎜ · 40㎏당 1.25~1.35㎡ ${links('hanil')}</p></div>
        <label>시공면적 ㎡<input type="number" data-area min="0" max="1000000000" step="any" placeholder="예시 1,000"></label>
        <label>여유분 %<input type="number" data-loss min="0" max="100" step="any" value="0"></label>
        <output aria-live="polite"></output>
        <p>벽·천장에 실제로 바를 면적을 입력하세요. 주택 연면적과 피해액만으로 발주량을 알 수 없습니다. 포대 수는 올림 처리합니다.</p>
      </div>
      <section class="ru-list ru-card"></section>
      <footer>전선은 우크라이나 내 점령 추정 영역의 외곽입니다. 해안과 국경도 포함하며 교전선·법적 경계·소유권과 일치하지 않을 수 있습니다. ${links('un')}
      <br>한국에서 수출할 때는 품목 사양과 HS 코드, 최종 사용자·용도, 목적지별 제재와 상황허가, 결제은행을 거래 전에 확인하세요. ${links('export')}
      <br>행정 경계·광산과 항만 16곳은 자원 모니터 자료를 가공했습니다. ${links('pw')} 광산 출처는 Global Energy Monitor(CC BY 4.0)입니다. ${links('coal','iron_ore')}</footer>
    </div>`;
    const slider = $('[type=range]');
    const base = $('[data-base]');
    const series = new Map(), layers = new Map();
    let timer;
    function stop() {
        clearInterval(timer);
        timer = null;
        $('[data-play]').textContent='▶ 재생';
    }
    function trend(visible) {
        $('.ru-trend').hidden = !visible;
        if (!visible) { stop(); return; }
        if (base.options.length!==dates.length+1) {
            for (let i=base.options.length-1; i<dates.length; i++) base.add(new Option(dates[i],String(i)));
        }
        const start=base.value==='prev'?Math.max(0,frame-1):Number(base.value);
        const [earlier,later]=[Math.min(start,frame),Math.max(start,frame)];
        const scope=id.startsWith('UA')?id:'UA';
        if (!series.has(scope)) {
            const shape=scope==='UA'?ids.filter(i=>i.startsWith('UA')).flatMap(i=>regions[i].geometry):regions[id].geometry;
            series.set(scope,{rows:strips(shape),values:[]});
        }
        const {rows,values}=series.get(scope);
        for (const date of dates.slice(values.length)) {
            if (!layers.has(date)) layers.set(date,strips(frames[date]));
            values.push(overlapShare(rows,layers.get(date)));
        }
        const low=Math.max(0,Math.floor(Math.min(...values)*2)/2-0.5);
        const high=Math.min(100,Math.ceil(Math.max(...values)*2)/2+0.5);
        const delta=+(values[later]-values[earlier]).toFixed(1);
        $('[data-summary]').textContent=name(scope)+' · 러시아 점령 추정 면적 비율';
        $('[data-change]').textContent=dates[earlier]+'  '+values[earlier].toFixed(1)+'% → '+dates[later]+'  '+values[later].toFixed(1)+'%  ('+(delta>0?'+':'')+delta+'%p)';
        $('[data-limits]').textContent=low+'~'+high+'% 눈금 · 지도 경계로 계산한 근삿값';
        const chart=$('.ru-plot');
        if (chart.children.length!==dates.length) chart.innerHTML=dates.map((date,k)=>`<button data-date="${k}" aria-label="${date}"></button>`).join('');
        [...chart.children].forEach((b,k)=>{
            b.title=dates[k]+' · '+values[k].toFixed(1)+'%';
            b.style.setProperty('--level',((values[k]-low)/(high-low))*95+'%');
            b.className=k===frame?'now':k===start?'base':'';
        });
        $('[data-first]').textContent=dates[0];
        $('[data-last]').textContent=dates.at(-1);
        return start;
    }
    function drawFrame() {
        const visible = $('[data-front]').checked;
        const areas = grey[dates[frame]];
        const shown = $('[data-grey]').checked;
        $('.ru-grey').innerHTML = shown && areas ? areas.map(poly=>
            `<path d="${path([poly])}" fill-rule="evenodd" fill="#b9b9b9" stroke="#cecece" stroke-width="0.8"/>`).join('') : '';
        $('[data-grey-info]').textContent = !areas ? '회색지대 미수록 · 통제 상태 판단 불가.' :
            shown ? '회색은 통제 주체가 불명확한 지역입니다.' : '회색지대 숨김.';
        slider.max = dates.length-1;
        slider.value = frame;
        $('.ru-date output').textContent = dates[frame];
        $('[data-prev]').disabled = frame === 0;
        $('[data-next]').disabled = frame === dates.length-1;
        const start=trend(visible);
        paintSites();
        desk();
        const range=$('[data-distance]');
        if (range) range.textContent=band(dist(selected));
        const front=$('.ru-front');
        if (!visible) { front.replaceChildren(); return; }
        const selectedPath=path(frames[dates[frame]]);
        const old=path(frames[dates[Math.min(start,frame)]]);
        const recent=path(frames[dates[Math.max(start,frame)]]);
        const difference=(key,a,b,color)=>`<mask id="${key}" maskUnits="userSpaceOnUse" x="0" y="0" width="840" height="580">
            <path d="${a}" fill="white" fill-rule="evenodd"/><path d="${b}" fill="black" fill-rule="evenodd"/></mask>
            <rect width="840" height="580" fill="${color}" mask="url(#${key})"/>`;
        front.innerHTML=`<path d="${selectedPath}" fill-rule="evenodd" stroke="#cce8ff" stroke-width=".8" fill="url(#ru-hatch)"/>` +
            (start===frame?'':difference('ru-more',recent,old,'#ffcc27')+difference('ru-less',old,recent,'#24e2ff'));
    }
    async function checkFrame() {
        if (checked) return;
        checked = true;
        const msg = $('[data-check]');
        msg.textContent = '최근 자료 확인 중…';
        const last = dates.at(-1);
        try {
            const extra = await newerFrame(last);
            if (extra) {
                const [date,polys,unknown] = extra;
                if (unknown) grey[date] = unknown;
                if (date > last) {
                    frames[date] = polys;
                    if (dates[frame] === last) frame++;
                    dates.push(date);
                }
                drawFrame();
            }
            msg.textContent = '최종 관측 ' + dates.at(-1);
        } catch {
            msg.textContent = '갱신 실패 · 저장본 ' + last;
        }
    }
    function value(i) {
        if (mode === 'housing') return housing[i];
        if (mode === 'damage') return damage[i]?.[0];
        if (mode === 'sown') return sown[i]?.[0];
        if (mode === 'mines') return local(i).length || undefined;
        return (records(rights,i).length + Number(!!(leased[i] || study.rusLand[i]))) || undefined;
    }
    function drawMap() {
        const [title, cuts, key] = {
            housing:['우크라이나 피해·파괴 주택 수 · 2024.01',[1000,5000,10000,25000],'1천 / 5천 / 1만 / 2.5만 동'],
            damage:['우크라이나 전 부문 직접 피해 · 2025.12',[1,5,10,20],'10 / 50 / 100 / 200억 달러'],
            sown:['작물 파종면적 · 2025',[500,1000,1500,2000],'50 / 100 / 150 / 200만 ha'],
            mines:['철광석·석탄 광산 수 · 폐광 포함',[2,5,10,20],'2 / 5 / 10 / 20곳'],
            rights:['지역별 투자·운영 및 임대 사례',[], '사례 수록 지역']
        }[mode];
        $('.ru-caption b').textContent = title;
        const colors = mode==='rights' ? [shades.rights[1]] : shades[mode];
        const fill = i => value(i) != null ? colors[cuts.filter(c=>value(i)>=c).length] :
            (mode==='mines' && records(assets,i).length) ? '#387466' :
            (mode==='housing' && reports[i]) ? '#286580' : '#1e2d3b';
        $('.ru-regions').innerHTML = ids.map(i =>
            `<path data-region="${i}" d="${paths[i]}" fill="${fill(i)}" class="${id===i?'chosen':''}" fill-rule="evenodd"><title>${name(i)} · ${value(i)==null ? '지역 자료 열기' : fmt(value(i)) + ({housing:'동',damage:'십억 달러',mines:'곳',sown:'천 ha',rights:'건'})[mode]}</title></path>`).join('');
        $('.ru-regions').insertAdjacentHTML('beforeend', `<path d="${paths[id]}" fill="none" pointer-events="none" class="chosen"/>`);
        $('.ru-labels').innerHTML = Object.entries(anchors).map(([i,pos])=>{
            const [x,y] = project(pos);
            const t = i==='UA-12' ? '드니프로' : name(i);
            return `<text x="${x}" y="${y}" class="${i===id?'chosen':''}">${t}</text>`;
        }).join('') + '<text x="335" y="445" class="sea">흑 해</text>';
        $('.ru-legend').innerHTML = `<span>${colors.map(c=>`<i style="background:${c}"></i>`).join('')}</span> ${cuts.length?'구간 경계 ':''}${key} · 진한 남색은 미수록
          ${mode==='housing'?' · 청색은 러시아 개별 발표':mode==='mines'?' · 녹색은 건재만 수록':''}`;
    }
    const asset = ([code,type,title,body,date,...refs]) => note([date+' · '+name(code)+' · '+type,title,body,...refs]);
    const stat = (label,number) => `<div class="ru-stat"><span>${label}</span><b>${number}</b></div>`;
    const lease = i => leased[i] ? `<p>Astarta의 2023년 임차 면적은 ${ha(leased[i])}입니다. 토지 등기 소유자는 확인되지 않았습니다. ${links('lease')}</p>` : '';
    function land(i) {
        if (!study.rusLand[i]) return lease(i);
        return `<p>Rusagro 관리 면적 ${ha(study.rusLand[i])} · 2025.06. 그룹 전체의 2024년 말 농지 소유 비율은 47%이고, 나머지는 임대입니다. 주별 소유 비율은 미확인입니다. ${links('rusLand','rusLease')}</p>`;
    }
    const farmSource = i => i.startsWith('RU') ? i.slice(3).toLowerCase() : 'uaFarm';
    const landRows=strips(ids.filter(i=>i.startsWith('UA')).flatMap(i=>regions[i].geometry));
    const byDate=new Map();
    const facilities=[...mines,...ports];
    const lookup=new Map(facilities.map(f=>[f.id,f]));
    let selected=lookup.get('gem-gcmt:M0983');
    const siteBtn=(f,label)=>`<button data-site="${esc(f.id)}" aria-pressed="${selected===f}">${label||esc(f.name)}</button>`;
    const cargo=p=>p.cargo.map(c=>esc(cargoNames[c]||c)).join(' · ')||'품목 미확인';
    function distances() {
        const day=dates[frame];
        if (!byDate.has(day)) {
            const line=contactSamples(landRows,frames[day]);
            const ds=new Map();
            for (const f of facilities) {
                let nearest=Infinity;
                for (const pt of line) nearest=Math.min(nearest,km(f.xy,pt));
                ds.set(f.id,nearest);
            }
            byDate.set(day,ds);
        }
        return byDate.get(day);
    }
    const dist=f=>distances().get(f.id);
    const near=f=>dist(f)<=Number($('[data-radius]').value);
    const halted=m=>m.status==='shut_in';
    function paintSites() {
        const pins=facilities.filter(f=>f.mineral ? $('[data-mines]').checked : $('[data-ports]').checked);
        const focus=$('[data-focus]').getAttribute('aria-pressed')==='true';
        const size=focus?1.75:$('[data-zoom]').getAttribute('aria-pressed')==='true'?3.35:5;
        const labelPorts=['port707','ua-erd','port1249','ua-ods','port833','ua-khe','port1112','port1326'];
        const state=$('[data-state]').value;
        const visible=f=>!f.mineral || (!state || f.status===state);
        const markers=pins.filter(visible).sort((a,b)=>Number(a===selected)-Number(b===selected));
        $('.ru-sites').innerHTML=markers.map(f=>{
            const [x,y]=project(f.xy);
            const title=esc(f.name)+' · '+(f.mineral?status[f.status]:'항만')+' · '+band(dist(f));
            const port=!f.mineral;
            const mark=port?'<path d="M0 -1.45 L1.45 0 0 1.45 -1.45 0Z" fill="#57dbff"/>':
                `<circle r="1" fill="${colors[f.status]}"/>`;
            const showLabel=port && (f===selected || labelPorts.includes(f.id));
            const offset=f.id==='port1112' ? [4.5,-1.8] : f.id==='port1249' ? [-1.6,3.8] : [0,3.7];
            return `<g transform="translate(${x} ${y})" data-site="${f.id}" role="button" aria-label="${title}" opacity="${near(f)||port||f===selected?1:.34}">
                <title>${title}</title>
                <g transform="scale(${size})" stroke="#08121b" stroke-width=".32">
                  ${f===selected?'<circle r="2.1" fill="none" stroke="white"/>':''}
                  ${mark}
                </g>${showLabel?`<text x="${size*offset[0]}" y="${size*offset[1]}" style="font-size:${size*2.55}px;stroke-width:${size*.6}px">${esc(f.name)}</text>`:''}</g>`;
        }).join('');
        const inRange=mines.filter(near);
        $('[data-near]').textContent=`전 지역 · 거리 내 광산 ${inRange.length}곳 중 중단 ${inRange.filter(halted).length}곳 / 항만 ${ports.filter(near).length}곳`;
    }
    function access(m) {
        const ru=m.region.startsWith('RU');
        const disputed=['UA-14','UA-09','UA-23','UA-65'].includes(m.region);
        const publicOwner=m.owners.some(([n])=>/State Enterprise|State Company|^GUP |^SE /i.test(n));
        const partner=publicOwner?'공공 소유 주체와 허가기관':m.owners.length?'기존 주주와 광업권자':'소유·허가 주체 미확인';
        const role=publicOwner?'공기업 기록이 있어 관할기관의 승인과 입찰·임대 공고부터 확인해야 합니다.':
            m.owners.length?'기록상 소유사와 광업권자의 일치 여부, 합작·증자 의사와 계약상 우선권을 확인해야 합니다.':'소유자와 채굴 허가 명의 확인이 먼저입니다.';
        const stage={shut_in:'재가동 계획, 침수·전력·복구비 확인 필요',closed:'폐광 복구 책임과 신규 허가 확인 필요',
            development:'개발 허가와 건설금융 약정 확인 필요',operating:'가동 지속 여부와 기존 주주 동의 확인 필요',unknown:'실사 전 가동 여부 미확인'};
        return `<h3>투자 참여 검토</h3><p><b>우선 확인 대상　${partner}</b></p><p>${stage[m.status]}. ${role}</p>`+
            (ru?`<p>미국인 등의 러시아 신규 투자와 EU 적용 대상의 러시아 광업 신규 투자에는 금지·제한이 있습니다. 한국 투자자도 러시아 측 승인과 제재 대상 실소유자, 결제은행을 확인해야 합니다. ${links('ofac','euRu','kotraRu')}</p>`:
            `<p>${disputed?'점령지 관련 거래 제한과 현장 통제권을 먼저 확인하세요. '+links('euRu')+' ':''}광구 개발은 우크라이나의 유효한 지하자원 사용허가 확인이 필요합니다. ${links('subsoil')}</p>`)+
            '<small>외부 투자자 모집·투자 적격 여부 미확인. 조업 중단은 매각 의사와 별개입니다.</small>';
    }
    function siteInfo(f) {
        if (!f) return '';
        const nearest=(arr,n)=>arr.map(t=>[t,km(f.xy,t.xy)]).sort((a,b)=>a[1]-b[1]).slice(0,n)
            .map(([t,d])=>siteBtn(t,esc(t.name)+' · 약 '+fmt(Math.round(d))+'㎞')).join('');
        const group=facilities.filter(t=>t!==f && km(f.xy,t.xy)<12);
        const other=group.length?`<details><summary>주변 또는 같은 좌표의 시설 ${group.length}곳</summary><div class="ru-links">${group.map(t=>siteBtn(t)).join('')}</div></details>`:'';
        const head=`<div class="ru-active"><small>${f.mineral?mineral[f.mineral]:'항만'} · ${name(f.region)} · 전선 추정 거리 <span data-distance>${band(dist(f))}</span></small>
            <h2>${esc(f.name)}</h2>`;
        if (!f.mineral) return head+`<small>${esc(f.original)} ${esc(f.locode||'')}</small>
          <p>품목군　${cargo(f)} ${links(f.source,...(f.id==='ua-ods'?['odCargo']:[]))}</p>
          ${f.bulk?stat('건화물선 입항 기록',fmt(f.bulk.calls)+'회')+stat('건화물선 수출 추정',fmt(f.bulk.export_t)+' t')+
            `<small>PortWatch 연간 집계 · 최근 자료 ${f.date} · 항만 전체 건화물선 기준</small>`:''}
          ${['port707','ua-erd','ua-khe'].includes(f.id)?`<p>우크라이나의 2022년 폐쇄 명령 대상. 현재 이용 가능 여부는 재확인이 필요합니다. ${links('closed')}</p>`:''}
          <p>좌표와 입항 통계로 현재 입항 허가나 품목별 하역 가능 여부를 확인할 수 없습니다.</p>
          <h3>가까운 광산 · 직선거리</h3><div class="ru-links">${nearest(mines,3)}</div>${other}</div>`;
        const deal=study.mineCases[f.id];
        return head+`<div>${flag(f)}　${links(f.mineral)} · ${f.release}</div>
            <p>기록상 소유자　<b>${ownerText(f)}</b></p>
            ${stat('연 생산량',quantity(f.production))}${stat('매장량',quantity(f.reserves))}
            <h3>가까운 항만 · 직선거리</h3><div class="ru-links">${nearest(ports,3)}</div>
            <small>실제 선적 관계·운송 경로 미확인</small>${other}
            ${deal?note(deal):'<p>개별 투자·지분 변동 공시 미수록</p>'}${access(f)}</div>`;
    }
    function severity() {
        if (!study.severity[id]) return '';
        const [day,category,source,rows]=study.severity[id];
        return `<div class="ru-severity"><b>피해 시설 중 ${category} 비중</b>　${links(source)}
            <small>${day} · ${category} 규모 / 전체 피해 규모</small>
            ${rows.map(([label,heavy,total,unit])=>`<div>${label}　${fmt(heavy)} / ${fmt(total)}${unit}
                <b>${(100*heavy/total).toFixed(1)}%</b><i style="width:${100*heavy/total}%"></i></div>`).join('')}</div>`;
    }
    function ownersInRange() {
        const groups=new Map();
        for (const m of mines.filter(near).filter(halted)) {
            const key=m.owners.map(([n])=>n).sort().join(' · ')||'미확인';
            if (!groups.has(key)) groups.set(key,[]);
            groups.get(key).push(m);
        }
        const sorted=[...groups].sort((a,b)=>b[1].length-a[1].length);
        return `<div class="ru-owners"><h3>거리 내 가동 중단 광산 · 소유사별</h3>
           <small>전 지역 · GEM 기록 기준 · 회사명을 눌러 광산 보기</small>
           ${sorted.map(([owner,items])=>`<details><summary><b>${items.length}곳</b>　${esc(owner)}</summary>
           <div class="ru-links">${items.map(m=>siteBtn(m,esc(m.name)+' · '+name(m.region))).join('')}</div></details>`).join('')||'<p>조건에 해당하는 중단 광산이 없습니다.</p>'}</div>`;
    }
    function desk() {
        const owners=$('.ru-owners');
        if (owners) owners.outerHTML=ownersInRange();
        const sites=local(id), subset=sites.filter(near);
        const state=$('[data-state]').value;
        const rows=subset.filter(m=>!state||m.status===state).sort((a,b)=>dist(a)-dist(b));
        const works=study.works[id]||[];
        const regionReports=reports[id]||[];
        const localPorts=ports.filter(p=>p.region===id);
        const stats=Object.entries(status).map(([k,label])=>[label,sites.filter(m=>m.status===k).length]).filter(([,n])=>n)
            .map(([label,n])=>label+' '+n+'곳').join(' · ');
        $('.ru-works').innerHTML=`<small>01　/　${name(id)} 지역 집계 · 거리 필터 미적용</small><h2>건축·토목 피해</h2>
            ${housing[id]!=null?stat('주택 피해 · KSE 2024.01',houses(housing[id]))+links('kse'):''}
            ${severity()}
            ${works.map(note).join('')||'<p>이 지역의 도로·교량 피해 규모는 별도 집계 미확인</p>'}
            ${regionReports.map(note).join('')}
            <p>시점·표본이 다른 수치는 합산하지 않습니다. 미복구 면적과 레미탈 발주량은 별도 조사 대상입니다.</p>
            ${id.startsWith('UA')?`<details><summary>우크라이나 전국 토목 피해 · KSE 2024.11</summary><p>도로 26,631㎞, 교량·횡단시설 344곳 피해. 도로 283억 달러, 교량 26억 달러, 항만·내륙수운 10억 달러의 피해 추정치입니다. ${links('roads')}</p></details>`:''}`;
        $('.ru-capital').innerHTML=`<small>02　/　${name(id)} · GEM 2026.08~09</small><h2>광산 가동·소유와 투자</h2>
            ${stat('지역 광산 '+sites.length+'곳 중 거리 조건 충족',subset.length+'곳 · 중단 '+subset.filter(halted).length+'곳')}
            <p>지역 전체　${stats||'이 지역의 철광석·석탄 광산 미수록'}</p>
            <small>선택일은 거리 계산에만 적용됩니다. 가동 기록과 지분은 당시 조사 기준이며 현장 통제와 다를 수 있습니다.</small>
            <div class="ru-rowlist">${rows.map(m=>`<button data-site="${m.id}" aria-pressed="${selected===m}">
              <span>${flag(m)} · ${mineral[m.mineral]} · ${band(dist(m))}</span><b>${esc(m.name)}</b>
              <small>${ownerText(m)}${study.mineCases[m.id]?' · 투자·권리 자료 있음':''}</small></button>`).join('')||'<p>조건에 맞는 광산이 없습니다.</p>'}</div>
            ${localPorts.length?`<h3>지역 항만</h3><div class="ru-links">${localPorts.map(p=>siteBtn(p)).join('')}</div>`:''}
            <h3>관련 기업과 거래 · 지역 전체</h3>
            ${sites.filter(m=>study.mineCases[m.id]).map(m=>siteBtn(m,esc(m.name)+' · '+study.mineCases[m.id][1])).join('')||'<p>개별 광산 투자 사례 미확인</p>'}
            ${records(assets,id).map(asset).join('')}
            ${records(rights,id).map(asset).join('')}
            <p>광산명이나 항만을 누르면 지도 옆에서 소유자·투자 조건과 인근 시설을 확인할 수 있습니다.</p>`;
    }
    function detail() {
        $('[data-pick]').value=selected?.id||'';
        $('.ru-detail').scrollTop=0;
        if (selected) {
            $('.ru-detail').innerHTML=siteInfo(selected)+jump(id,name(id)+' 지역 자료 보기')+ownersInRange();
            return;
        }
        const farm = sown[id], amount = damage[id], sites = local(id);
        const fields = farm ? stat('2025 파종면적', ha(farm[0])) +
            (farm.length>1 ? stat('곡물·두류',ha(farm[1]))+stat('공업작물',ha(farm[2])) : '') +
            (id==='RU-ROS' ? '<p>겨울밀 281.7만 ha · 해바라기 102.23만 ha</p>' : '') +
            (id==='RU-BEL' ? '<p>접경 경작지 약 18만 ha가 윤작에서 제외됐다고 주 농업부가 밝혔다.</p>' : '') +
            links(farmSource(id)) : '<p>주별 파종 자료 미수록</p>';
        const regional = records(rights,id).map(asset).join('');
        const materials = records(assets,id).map(asset).join('');
        const losses = (housing[id] != null ? stat('피해 주택 · 2024.01',houses(housing[id])) : '') +
            (amount ? stat('전 부문 직접 피해',usd(amount[0])) + stat('10년 복구 필요액',usd(amount[1])) +
            `<p>전 부문 금액은 2025년 말 기준입니다. ${links('rdna',...(housing[id]!=null?['kse']:[]))}</p>` : '') +
            (reports[id] || []).map(note).join('');
        const summary = sites.length ? stat('철광석·석탄 광산',sites.length+'곳 · 가동 기록 '+sites.filter(s=>s.status==='operating').length+'곳') : '';
        const panels = {
            losses:losses || '<p>비교 가능한 피해 자료가 없습니다. 미집계 지역에도 피해가 있을 수 있습니다.</p>',
            mines:materials + summary + (mode==='mines' && !summary && !materials ? '<p>수록된 광산과 원료가 없습니다.</p>' : ''),
            sown:fields + land(id),
            rights:regional + (mode==='rights' ? land(id) : '') || (mode==='rights' ? '<p>이 지역의 개별 거래는 미확인입니다. 아래에서 전국 사례를 볼 수 있습니다.</p>' : '')
        };
        const first = ['housing','damage'].includes(mode) ? 'losses' : mode;
        $('.ru-detail').innerHTML = `<small>${country(id)}　/　${id}</small><h2>${name(id)}</h2>` +
            [first,...Object.keys(panels).filter(k=>k!==first && !(k==='sown' && mode==='rights'))]
                .map(k=>panels[k]).join('') + ownersInRange();
        $('.ru-detail').scrollTop = 0;
    }
    const quantity = q => q ? fmt(q[1]) + ' t · '+q[0] : '미확인';
    function mineList() {
        const sites = local(id);
        const rows = [...sites,...mines.filter(m=>m.region!==id)].map(m=>`<tr data-kind="${m.mineral}" data-same="${m.region===id}">
            <td>${jump(m.region,name(m.region))}</td><td>${siteBtn(m)}<small>${mineral[m.mineral]} · ${status[m.status]}</small></td>
            <td>${quantity(m.production)}</td><td>${quantity(m.reserves)}</td>
            <td>${m.owners.map(([n,p])=>esc(n)+(p!=null?' '+fmt(p)+'%':'')).join('<br>')||'미확인'}</td>
            <td>${links(m.mineral)}<small>${m.release}</small></td></tr>`).join('');
        return `<h2>건재 원료와 광산</h2><div class="ru-articles">${assets.map(asset).join('')}</div>
          <h3>철광석·석탄 광산 ${mines.length}곳 · ${name(id)} ${sites.length}곳</h3>
          <p>철광석과 석탄은 주변 산업 지표입니다. 가동 상태와 소유자는 GEM 등록 당시 기록이며 현재 지배권이나 공급 가능 물량은 별도 확인이 필요합니다.</p>
          <div class="ru-tools"><label><input type="checkbox" data-local ${sites.length?'checked':''}> 선택 지역만</label>
          <select aria-label="광종 필터" data-kind><option value="">모든 광종</option><option value="coal">석탄</option><option value="iron_ore">철광석</option></select>
          <input type="search" placeholder="광산·소유자 검색" aria-label="광산·소유자 검색"><span data-count></span></div>
          <div class="ru-table"><table><thead><tr><th>지역</th><th>광산 / 상태</th><th>연 생산량 · 연도</th><th>매장량 · 연도</th><th>기록상 소유자</th><th>출처</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    }
    function filter() {
        const term = $('[type=search]').value.toLowerCase().trim();
        const kind = $('select[data-kind]').value;
        let count = 0;
        root.querySelectorAll('tr[data-kind]').forEach(tr=>{
            tr.hidden = ($('[data-local]').checked && tr.dataset.same==='false') ||
                (kind && tr.dataset.kind!==kind) || !tr.textContent.toLowerCase().includes(term);
            if (!tr.hidden) count++;
        });
        $('[data-count]').textContent = count+'곳';
    }
    function list() {
        const box = $('.ru-list');
        if (mode==='mines') {
            box.innerHTML = mineList();
            filter();
            return;
        }
        if (mode==='rights') {
            box.innerHTML = `<h2>소유권과 투자 내역</h2><p>조사한 사례에서 미국 정부로 농지·광산 소유권이 넘어간 거래는 확인되지 않았습니다. 아래의 투자 조건과 사업자 선정 이력은 개별 등기부 확인을 대신할 수 없습니다.</p>
              <div class="ru-articles">${rights.map(row=>`<div>${asset(row)}${row[0]==='UA'?'':jump(row[0],name(row[0])+' 보기')}</div>`).join('')}</div>
              <h3>러시아 농지 · Rusagro의 2025년 6월 관리 면적 ${links('rusLand')}</h3>
              <div class="ru-links">${Object.entries(study.rusLand).map(([i,k])=>jump(i,name(i)+' '+ha(k),'sown')).join('')}</div>
              <h3>농지 임대 · Astarta의 2023년 공시 ${links('lease')}</h3><div class="ru-links">${Object.entries(leased).map(([i,k])=>jump(i,name(i)+' '+ha(k),'sown')).join('')}</div>`;
            return;
        }
        const farm = mode==='sown';
        const sorted = ids.filter(i=>farm?sown[i]:damage[i]).sort((a,b)=>(value(b)??-1)-(value(a)??-1));
        const max = value(sorted[0]) || 1;
        const bar = i => `<i style="width:${(value(i)||0)/max*100}%"></i>`;
        box.innerHTML = farm ? `<h2>주요 농경지 · 2025년</h2><p>파종면적 기준입니다. 전시 통계 범위와 실제 경작 가능 면적은 다를 수 있습니다. 필지 경계와 소유권은 포함하지 않습니다.</p>` :
            `<h2>우크라이나 지역별 피해</h2><p>2024년 1월 주택 동수는 KSE 지도의 천 동 단위를 환산했습니다. 2024년 11월 전국 피해 주택 면적은 약 9,000만 ㎡입니다. ${links('kse','kseArea')}</p>
            <p>2025년 말 전 부문 직접 피해는 1,951억 달러, 주택 부문 10년 복구 필요액은 898억 달러입니다. 피해 주택 호수의 85%가 공동주택입니다. 표에는 지역 미배분액이 빠져 있습니다. ¹ 반올림한 0은 무피해를 뜻하지 않습니다. ${links('rdna')}</p>`;
        if (!farm) {
            box.innerHTML = `<h2>러시아 접경·남부 지역의 주택 피해와 복구</h2>
              <p>주정부 누계와 도시별 사건 보고가 섞여 있습니다. 주택 호수, 건물 동수, 지원증 건수를 구분해 보세요.</p>
              <div class="ru-articles">${['RU-BEL','RU-KRS','RU-BRY','RU-ROS','RU-VOR','RU-KDA'].map(i=>
                `<div>${jump(i,name(i))}${reports[i].map(note).join('')}</div>`).join('')}</div>` + box.innerHTML;
        }
        box.innerHTML += `<div class="ru-table"><table><thead><tr><th>지역</th>${farm?'<th>파종면적</th><th>곡물·두류</th><th>공업작물</th><th>출처</th>':'<th>피해 주택 · 2024.01</th><th>전 부문 피해 · 2025.12</th><th>전 부문 복구 필요액</th>'}</tr></thead><tbody>
          ${sorted.map(i=>`<tr><td>${jump(i,country(i)+' · '+name(i))}</td>${farm ?
            `<td>${ha(sown[i][0])}${bar(i)}</td><td>${sown[i][1]?ha(sown[i][1]):'—'}</td><td>${sown[i][2]?ha(sown[i][2]):'—'}</td><td>${links(farmSource(i))}</td>` :
            `<td>${houses(housing[i])}${mode==='housing'?bar(i):''}</td><td>${usd(damage[i][0])}${mode==='damage'?bar(i):''}</td><td>${usd(damage[i][1])}</td>`}</tr>`).join('')}</tbody></table></div>`;
    }
    function render() {
        $('select').value = id;
        root.querySelectorAll('[data-tab]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.tab===mode));
        root.querySelectorAll('.ru-links [data-region]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.region===id));
        drawMap();
        trend($('[data-front]').checked);
        if ($('[data-focus]').getAttribute('aria-pressed')==='true') zoom('region');
        else paintSites();
        desk();
        detail();
        list();
    }
    function zoom(on) {
        const focus = on==='region';
        $('[data-zoom]').setAttribute('aria-pressed',on===true);
        $('[data-zoom]').textContent = on===true ? '전체 보기' : '동부 확대';
        $('[data-focus]').setAttribute('aria-pressed',focus);
        $('[data-focus]').textContent = focus ? '전체 보기' : '선택 지역 확대';
        const svg = $('svg');
        svg.classList.toggle('ru-focused',focus);
        if (focus) {
            const {x,y,width,height} = $('.ru-regions .chosen').getBBox();
            const span = Math.max(145, width+24, (height+24)*1.45);
            svg.setAttribute('viewBox',[x+(width-span)/2,y+(height-span/1.45)/2,span,span/1.45].join(' '));
        } else svg.setAttribute('viewBox',on?'305 87 504 398':'0 0 840 580');
        paintSites();
    }
    function calc() {
        const result = mortar($('[data-area]').valueAsNumber,$('[data-loss]').valueAsNumber);
        $('.ru-calc output').innerHTML = result ?
            '<b>'+result.map(n=>fmt(n*0.04)).join(' ~ ')+' t</b><br>'+result.map(fmt).join(' ~ ')+'포' :
            '면적과 여유분(0~100%)을 입력하세요';
    }
    function seek(n) {
        frame = Math.max(0,Math.min(n,dates.length-1));
        $('[data-front]').checked = true;
        drawFrame();
        checkFrame();
    }
    function pick(key,fromMap=false) {
        stop();
        selected=lookup.get(key);
        if (selected) {
            id=selected.region;
            $(selected.mineral?'[data-mines]':'[data-ports]').checked=true;
            if (selected.mineral && $('[data-state]').value!==selected.status) $('[data-state]').value='';
            if (!fromMap) $('[data-focus]').setAttribute('aria-pressed','true');
        }
        render();
        if (matchMedia('(max-width:920px)').matches) $('.ru-detail').scrollIntoView({block:'start'});
        else if (!fromMap) $('.ru-grid').scrollIntoView({block:'start'});
    }
    root.addEventListener('click',e=>{
        const b = e.target.closest('button, [data-region], [data-site]');
        if (!b) return;
        const a = b.dataset;
        if ('play' in a) {
            if (timer) return stop();
            if (frame===dates.length-1) seek(0);
            b.textContent='Ⅱ 정지';
            timer=setInterval(()=>{
                if (!root.isConnected || frame===dates.length-1) return stop();
                seek(frame+1);
            },850);
            return;
        }
        if ('date' in a || 'latest' in a || 'prev' in a || 'next' in a) stop();
        if ('date' in a) return seek(Number(a.date));
        if ('latest' in a) return seek(dates.length-1);
        if ('prev' in a || 'next' in a) return seek(frame+('next' in a?1:-1));
        if ('focus' in a) return zoom(b.getAttribute('aria-pressed')==='true' ? false : 'region');
        if ('zoom' in a) return zoom(b.getAttribute('aria-pressed')!=='true');
        if (a.site) return pick(a.site,!!b.closest('svg'));
        if (a.tab) { mode = a.tab; selected=null; }
        if (a.region) {
            stop();
            selected=null;
            id = a.region;
            if (a.mode) mode = a.mode;
            if (!b.closest('svg') && $('[data-focus]').getAttribute('aria-pressed')!=='true') zoom(false);
        }
        const back = b.closest('.ru-list');
        render();
        if (back) $('.ru-toolbar').scrollIntoView({block:'start'});
    });
    $('[data-pick]').onchange=e=>pick(e.target.value);
    for (const field of ['state','radius','mines','ports']) {
        $(`[data-${field}]`).onchange=()=>{
            const state=$('[data-state]').value;
            if (selected && (selected.mineral ? !$('[data-mines]').checked || (state && state!==selected.status) : !$('[data-ports]').checked)) {
                selected=null;
                detail();
            }
            paintSites();
            desk();
        };
    }
    $('select').onchange = e=>{ selected=null; id=e.target.value; if ($('[data-zoom]').getAttribute('aria-pressed')==='true') zoom(false); render(); };
    $('[data-front]').onchange = ()=>{ drawFrame(); checkFrame(); };
    $('[data-grey]').onchange = ()=>{ drawFrame(); checkFrame(); };
    base.onchange = ()=>{ stop(); drawFrame(); };
    slider.oninput = ()=>{ stop(); seek(+slider.value); };
    $('.ru-list').oninput = () => { if (mode==='mines') filter(); };
    $('.ru-calc').oninput = calc;
    render();
    zoom(true);
    drawFrame();
    calc();
    checkFrame();
}
