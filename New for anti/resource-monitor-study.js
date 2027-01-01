(() => {
    let data, active=false, theme='all', stage='all', use='all', country='USA', selected='epa-1013810', sea='all';
    const countries={ALL:'전체 국가',USA:'미국',AUS:'호주',NOR:'노르웨이',GBR:'영국',BRA:'브라질',CAN:'캐나다',IDN:'인도네시아',MYS:'말레이시아',JPN:'일본',KOR:'한국',CHN:'중국',IND:'인도',SAU:'사우디아라비아',DEU:'독일',DNK:'덴마크',NLD:'네덜란드',ISL:'아이슬란드',CHL:'칠레'};
    const boxes={"ALL":[[-130,-56],[157,75]],"CHN":[[100,20],[125,45]],"IND":[[68,6],[90,34]],"SAU":[[34,16],[56,33]],"DEU":[[5,47],[16,56]],"DNK":[[7,54],[13,58]],"NLD":[[3,50],[8,54]],"ISL":[[-25,63],[-13,67]],"CHL":[[-77,-56],[-65,-17]],"USA":[[-126,23],[-66,51]],"AUS":[[110,-45],[156,-9]],"NOR":[[-4,55],[29,74]],"GBR":[[-11,49],[4,62]],"BRA":[[-49,-29],[-38,-20]],"CAN":[[-125,42],[-44,61]],"IDN":[[94,-12],[142,7]],"MYS":[[98,0],[121,9]],"JPN":[[126,29],[147,47]],"KOR":[[124,33],[132,39]]};
    const zooms={
        USA:{gulf:['멕시코만',[[-96,25],[-83,31]]],texas:['텍사스 주변',[[-106,28],[-94,36]]]},
        AUS:{west:['서호주 해상',[[112,-23],[121,-17]]]},
        NOR:{north:['북해 확대',[[0,57],[6.8,62.25]]],west:['노르웨이해',[[3,62],[12,68]]],polar:['바렌츠해',[[14,69],[24,74]]]},
        GBR:{bay:['리버풀만',[[-4.5,53],[-2.8,54.1]]]},
        BRA:{santos:['산투스 분지',[[-44,-26.3],[-41,-23.6]]]},
        MYS:{sarawak:['사라왁 해상',[[111,3],[114,6]]]}
    };
    const bounds=()=>sea==='all'?boxes[country]:zooms[country][sea][1];
    const inBox=([x,y])=>{
        const [[w,s],[e,n]]=bounds();
        return x>=w&&x<=e&&y>=s&&y<=n;
    };
    const colors={candidate:[148,91,220],ongoing:[29,142,210],production:[18,85,140],dry:[213,74,60],
        inject:[0,140,104],closed:[98,107,119],other:[179,118,27]};
    const labels={candidate:'발견·저장 후보',ongoing:'허가·시추·개발',production:'생산 이력',dry:'건공·부적합',
        inject:'포집·활용·저장',closed:'중단·폐쇄·종료',other:'평가·검토'};
    const states={
        discovery:['candidate','석유·가스 발견'],suitable:['candidate','저장 적합성 확인'],
        proposed:['other','저장 구상'],dry:['dry','건공'],rejected:['dry','사업 부적합'],
        appraised:['other','평가정 확인'],permit:['ongoing','허가·승인'],drilling:['ongoing','시추 중'],
        completed:['other','시추공 완결'],sidetrack:['other','우회 시추'],suspended:['closed','일시 중단'],
        develop:['ongoing','개발 결정'],production:['production','생산 이력'],closed:['closed','시추공 폐쇄'],
        stopped:['closed','중단·종료'],inject:['inject','주입 이력'],review:['other','검토 단계'],
        pilot:['ongoing','실증 착수'],using:['inject','가동 보고'],commissioned:['ongoing','설비 인도 · 공급 미확인'],captured:['inject','포집 설비'],stored:['inject','저장 보고']
    };
    const group=r=>states[r.status][0];
    const title=r=>r.raw==='INJECTING'?'주입 중':r.id==='asia-tomakomai'?'주입 목표 달성':states[r.status][1];
    const color=r=>colors[group(r)];
    const themeName=r=>r.theme==='ep'?'E&P':'CCUS';
    // Where the CO₂ goes. EOR and EGR use it to produce more oil or gas; they are not product conversion.
    const uses={product:'제품 전환',direct:'온실 등 직접 공급',process:'공정 재투입',eor:'원유 회수 증진(EOR)',egr:'가스 회수 증진(EGR)',storage:'저장 전용',unknown:'용도 미확인'};
    const utilised=['product','direct','process','eor','egr'];
    const useMatch=r=>use==='all'||(use==='ccu'?utilised.includes(r.co2?.use):r.co2?.use===use);
    const matches=r=>(country==='ALL'||country===r.iso)&&useMatch(r)&&(theme==='all'||theme===r.theme)&&(stage==='all'||group(r)===stage);
    const stamp=r=>r.result?.date||r.updated||r.date||r.start||'';
    const rows=()=>data.areas.filter(r=>matches(r)&&r.pos&&inBox(r.pos))
        .sort((a,b)=>stamp(b).localeCompare(stamp(a)));
    const current=()=>{
        const list=rows();
        return list.find(r=>r.id===selected)||list[0];
    };
    const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const pick=id=>{
        if(!rows().some(r=>r.id===id))sea=stage=theme=use='all';
        selected=id;
    };
    const link=(url,text)=>/^https:\/\//.test(url)?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(text)} ↗</a>`:'';
    const dot=r=>`<span style="color:rgb(${color(r)})" aria-hidden="true">●</span>`;
    const legend=()=>Object.entries(labels).map(([k,v])=>`<span><i class="rm-dot" style="--c:rgb(${colors[k]})"></i>${v}</span>`).join(' ');
    const options=(list,value)=>Object.entries(list).map(([v,l])=>`<option value="${v}" ${value===v?'selected':''}>${l}</option>`).join('');
    const distanceKm=([lon,lat],[x,y])=>{
        const rad=Math.PI/180;
        const chord=Math.sin((y-lat)*rad/2)**2+
            Math.cos(lat*rad)*Math.cos(y*rad)*Math.sin((x-lon)*rad/2)**2;
        return 12742*Math.asin(Math.sqrt(Math.min(1,chord)));
    };
    const compareNearby=origin=>{
        if(origin.approx)return ''; // a city point says nothing about distance
        const nearby=data.areas.filter(r=>r.iso===origin.iso&&r.pos&&!r.approx&&r.id!==origin.id)
            .map(r=>({r,km:distanceKm(origin.pos,r.pos)}))
            .filter(item=>item.km<=100).sort((a,b)=>a.km-b.km);
        if(!nearby.length)return '';
        const sections=[
            ['발견·생산',['discovery','production']],
            ['저장 평가·주입·저장 보고',['suitable','inject','stored']],
            ['건공·폐쇄·중단',['dry','closed','stopped','rejected','suspended']],
            ['시추·개발·기타 기록',[]]
        ];
        const groups=sections.map(([label])=>({label,items:[]}));
        for(const item of nearby){
            const index=sections.findIndex(([,statuses])=>statuses.includes(item.r.status));
            groups[index<0?groups.length-1:index].items.push(item);
        }
        const entries=items=>items.map(({r,km})=>{
            const dist=km===0?'동일 좌표':km<0.1?'100 m 이내':km.toFixed(1)+' km';
            return `<button type="button" class="rm-link" data-area-pick="${esc(r.id)}">
                ${dot(r)} ${esc(r.name)} · ${title(r)} · ${dist}</button>`;
        }).join('');
        return `<details class="rm-refs rm-neighbors"><summary>반경 100 km 비교 · ${nearby.length}건</summary>
            <p class="rm-small">같은 국가의 전체 단계와 구분을 조회합니다. 항목을 선택하면 해당 위치로 이동하며 필터가 넓어질 수 있습니다.</p>
            ${groups.filter(g=>g.items.length).map(({label,items})=>`<div><b>${label} ${items.length}건</b>
                ${entries(items.slice(0,3))}${items.length>3?`<details><summary>나머지 ${items.length-3}건</summary>${entries(items.slice(3))}</details>`:''}</div>`).join('')}
            <p class="rm-small">등록 좌표 간 직선거리입니다. 지층 연결성·수송 경로·사업성 판단에는 별도 조사가 필요합니다.</p></details>`;
    };
    const tonnes=v=>v.toLocaleString('ko-KR',{maximumFractionDigits:5})+' tCO₂';
    const captureHistory=id=>{
        const records=data.sources.filter(r=>r.metric==='captured_tCO2'&&r.facilities.includes(id))
            .sort((a,b)=>b.period.localeCompare(a.period));
        if(!records.length)return '';
        const latest=records[0];
        const year=latest.period.slice(0,4);
        const yearRows=records.filter(r=>r.period.startsWith(year+'-'));
        const total=yearRows.reduce((sum,r)=>sum+r.value,0);
        const prior=records.find(r=>r.period===year+'-Q'+(Number(latest.period.at(-1))-1));
        const diff=prior&&prior.value>0?(latest.value/prior.value-1)*100:null;
        return `<section class="rm-capture">
            <h4>분기별 CO₂ 포집량</h4>
            <p>${year}년 보고된 ${yearRows.length}개 분기 합계 <strong>${tonnes(total)}</strong>
            ${diff==null?'':`<br>${esc(latest.period)} 전 분기 대비 ${diff>0?'+':''}${diff.toFixed(1)}%`}</p>
            <table><thead><tr><th>분기</th><th>포집량<br>tCO₂</th><th>가용률</th><th>배출 강도<br>tCO₂/GWh</th></tr></thead>
            <tbody>${records.map(r=>`<tr><td>${link(r.url,r.period)}</td><td>${r.value.toLocaleString('ko-KR')}</td>
              <td>${r.availability_pct==null?'미확인':r.availability_pct+'%'}</td>
              <td>${r.emissions_tCO2_GWh??'미확인'}</td></tr>`).join('')}</tbody></table>
            ${records.filter(r=>r.operating_note).map(r=>`<p>${link(r.url,r.period)} · ${esc(r.operating_note)}</p>`).join('')}
            <p class="rm-small">분기별 영구 저장량과 추가 공정 배출량을 확인해야 순감축량을 계산할 수 있습니다.</p></section>`;
    };
    const impact=()=>{
        const a=data.abatement;
        const plant=data.areas.find(r=>r.id.startsWith('power-bd3-'));
        return `<h4>탄소 감축 근거</h4><p><b>${a.project}</b> · ${esc(a.scope)}</p>
            <p>저장량 ${a.stored_mt}백만 톤 · 자체 배출 ${a.emitted_mt}백만 톤<br>
            <b>순감축 전망 ${a.net_mt}백만 톤 (${a.ratio_pct}%)</b></p>
            <p>운송·저장 과정만 포함한다. 포집 공정과 개별 주입정의 실측 감축량은 이 수치로 알 수 없다.</p>
            ${link(a.url,'사업자 보고서 44쪽')}
            ${plant?`<h4>Boundary Dam 3호기</h4>${captureHistory(plant.facility)}`:''}`;
    };
    const outputHtml=r=>{
        const o=r.output, rows=[];
        const est=o.kind+(o.period?' · '+o.period:'');
        rows.push(['CO₂ 이용량',o.co2_t==null?'미확인':tonnes(o.co2_t)+(o.kind==='실적'?'':'/년')]);
        rows.push([o.product||'제품',o.value==null?'물량 미확인':o.value.toLocaleString('ko-KR')+' '+o.unit]);
        return `<table class="rm-metrics"><tbody>${rows.map(([k,v])=>`<tr><td>${esc(k)}</td><td>${esc(v)}</td></tr>`).join('')}</tbody></table>
            <p class="rm-small"><b>${esc(est)}</b>${o.kind==='실적'?'입니다.':'입니다. 실제 이용량이나 생산량이 아닙니다.'} 제품 물량과 CO₂ 이용량은 서로 다른 값입니다.</p>`;
    };
    const quantity=r=>{
        if(r.output) return outputHtml(r);
        if(!r.metric) return '';
        const m=r.metric, kind={stored:'저장 보고량',injected:'주입량',captured:'포집량'}[m.kind];
        if(m.kind==='captured'&&r.facility)return captureHistory(r.facility);
        return `<p>${esc(m.period)} · ${kind}<br><strong>${tonnes(m.value)}</strong></p>
            ${r.annual?`<details class="rm-refs"><summary>연도별 저장 보고량</summary>
              <table class="rm-metrics"><tbody>${r.annual.map(([y,v])=>`<tr><td>${y}년</td><td>${tonnes(v)}</td></tr>`).join('')}</tbody></table>
              <p>미보고 연도 제외 · 원문 부호 유지</p></details>`:''}
            <p class="rm-small">순감축량 산정에는 추가 공정 배출량 등 별도 자료가 필요합니다.</p>`;
    };
    const related=r=>{
        const ref=data.sources.find(s=>s.id===r.relation_source);
        const next=data.areas.find(a=>a.id===r.related);
        if(!ref||!next)return '';
        const storage=r.status==='stored'?r:next;
        const storageText=storage.metric?.kind==='stored'?
            `${esc(storage.name)} · ${esc(storage.metric.period)} 저장 보고량 ${tonnes(storage.metric.value)}`:'저장 실적 미확인';
        return `<div class="rm-small"><b>사업 연결</b>
            <p>발전소 포집 실적　해당 연도 미확인<br>수송　${link(ref.url,'사업 설계상 파이프라인')} · 수송량 미확인<br>
            ${link(storage.url,storageText)}</p><p>발전소별 저장 기여량과 순감축량은 미산정입니다.</p><p>${esc(ref.summary)} ${link(ref.url,ref.agency)}</p>
            <button class="rm-link" data-area-pick="${esc(next.id)}">${esc(next.name)} 보기 →</button></div>`;
    };
    const detail=(r,allowSite=false)=>{
        if(!r)return '<p>이 조건에 해당하는 지도 위치가 없습니다.</p>';
        const nearby=rows().filter(x=>x.id!==r.id && x.pos.join()===r.pos.join());
        return `<section class="rm-study-detail"><h4>${dot(r)} ${esc(r.name)} · ${title(r)}</h4>
          <p>${themeName(r)} · ${esc(r.area)} ${r.licence?' · '+esc(r.licence):''}${r.operator?'<br>'+esc(r.operator):''}</p>
          ${r.co2?`<p><b>CO₂ 사용처　${uses[r.co2.use]}</b><br>${esc(r.co2.note)} ${link(r.co2.url||r.url,'근거')}</p>`:''}
          ${quantity(r)}<p>${esc(r.reason)}</p>
          ${r.discovery?`<p>등록 발견명　${esc(r.discovery)}</p>`:''}
          <p class="rm-small">${esc([r.date,r.basis,r.raw,r.content,r.updated].filter(Boolean).join(' · '))}
          ${r.start?'<br>착수 '+esc(r.start):''} ${r.end?' · 시추 종료 '+esc(r.end):''}</p>
          ${r.status==='dry'&&r.raw==='DRILLING'?'<p>등록부에는 시추 중으로 남아 있어 이후 건공 발표를 우선 표시했다.</p>':''}
          <p>${link(r.url,r.agency||(r.sync?'시추공 등록부':'사업 자료'))}　
          ${r.coord_url?link(r.coord_url,'좌표 출처'):''}
          ${r.permit?link(r.permit.url,r.permit.date+' 허가'):''}
          ${r.result&&r.result.url!==r.url?link(r.result.url,r.result.date+' 조사 결과'):''}</p>
          ${r.related?related(r):''}
          ${allowSite&&r.facility?`<button class="rm-link" data-rm-study="${esc(r.facility)}">연결 시설 보기 →</button>`:''}
          ${nearby.map(x=>`<button class="rm-link" data-area-pick="${esc(x.id)}">같은 위치 · ${esc(x.name)} (${title(x)})</button>`).join('')}
          ${compareNearby(r)}
          </section>`;
    };
    const unlocated=()=>data.areas.filter(r=>matches(r)&&!r.pos&&sea==='all').map(r=>
        `<section class="rm-small"><h4>${dot(r)} ${esc(r.name)} · ${title(r)}</h4>
         <p>좌표 미확인 · ${esc([r.area,r.date].filter(Boolean).join(' · '))}</p>${r.output?`<p>${esc(r.co2.note)}</p>${outputHtml(r)}`:''}<p>${esc(r.reason)}</p>${link(r.url,r.agency)}</section>`).join('');
    const controls=()=>{
        const list=rows(), id=current()?.id;
        const seas=Object.fromEntries(Object.entries(zooms[country]||{}).map(([k,[label]])=>[k,label]));
        return `<div class="rm-study-choices">
        <label>국가 <select data-area-filter="country">${options(countries,country)}</select></label>
        ${zooms[country]?`<label>지역 <select data-area-filter="sea">${options({all:'전체 지역',...seas},sea)}</select></label>`:''}
        <label>구분 <select data-area-filter="theme">${options({all:'전체',ep:'E&P',ccus:'CCUS'},theme)}</select></label>
        <label>단계 <select data-area-filter="stage">${options({all:'전체 단계',...labels},stage)}</select></label>
        <label>지도 기록 ${list.length}건 <select data-area-filter="selected" ${list.length?'':'disabled'}>
        ${list.map(r=>`<option value="${esc(r.id)}" ${r.id===id?'selected':''}>${esc(r.name)} · ${title(r)}</option>`).join('')}</select></label></div>`;
    };
    const note=()=>`<p class="rm-small">${country==='USA'?'멕시코만 탐사공은 2026년 이후 착수분, EPA 저장 실적은 2023년 보고 시설입니다. ':country==='NOR'?'2026년 이후 탐사와 CCUS 이력입니다. ':''}자료 시점의 기록입니다. 폐공만으로 건공을 판정하지 않으며, 발견·저장 후보는 상업성이 확인된 곳과 구분합니다. ‘기존 시설 대표점’ 좌표는 Global Energy Monitor(CC BY 4.0) 자료이며 시추공이나 주입정의 위치가 아닙니다. 속 빈 점은 GeoNames(CC BY 4.0)의 도시 대표점이며 시설 위치가 아닙니다. 노르웨이 자료는 해양청 공개 자료(NLOD)를 가공했습니다.</p>`;
    const panel=()=>`<h3>${theme==='ep'?'탐사 시추 기록':theme==='all'?'세계 탐사·저장 지도':use==='storage'?'지하 저장 기록':'CCU · CO₂ 활용'}</h3>${theme==='ep'?'<p class="rm-small">시추공의 허가, 시추, 결과 기록입니다. 이미 생산한 대표 유전 기록도 일부 들어 있습니다.</p>':''}${use==='storage'?'<p class="rm-small">염수층 같은 다른 지층에 넣는 사업과 유·가스전을 저장소로 쓰는 사업이 함께 들어 있습니다. 기록마다 어떤 지층인지는 아직 나누지 못했습니다. 유·가스전과 이어진 것이 확인된 사업은 첫 번째 메뉴에 있습니다.</p>':''}${country==='NOR'?'<p><button type="button" class="rm-link" data-field-open>노르웨이 전통 유·가스전 보기 →</button></p>':''}${usePanel()}${controls()}${detail(current(),true)}${unlocated()}${note()}<details class="rm-refs"><summary>포집량과 순감축 전망</summary>${impact()}</details>`;
    const layer=h=>{
        const id=current()?.id;
        return new h.ScatterplotLayer({id:'rm-study-wells', data:rows(),getPosition:r=>r.pos,pickable:true,
        radiusUnits:'pixels',getRadius:r=>r.id===id?10:6,getFillColor:r=>r.approx?[12,24,38,255]:color(r),stroked:true,
        getLineColor:[245,250,252],lineWidthUnits:'pixels',getLineWidth:r=>r.approx?2.5:1.5,updateTriggers:{getRadius:id}});
    };
    const change=target=>{
        const key=target.dataset.areaFilter;
        if(key==='country') {country=target.value; sea=stage='all'; if(use==='all')theme='all'; selected=country==='USA'?'epa-1013810':'';}
        else if(key==='sea') sea=target.value;
        else if(key==='theme') {theme=target.value; use='all';}
        else if(key==='stage') stage=target.value;
        else if(key==='selected') selected=target.value;
        else return false;
        selected=current()?.id||'';
        return true;
    };
    /** Open on one country and one side of it, everything else unfiltered. */
    const focus=(iso,side,id='')=>{country=iso;theme=side;sea=stage=use='all';selected=id;selected=current()?.id||'';};
    const setUse=v=>{theme='ccus';stage=sea='all';use=v;selected=current()?.id||'';};
    const focusUse=(v='ccu')=>{country='ALL';setUse(v);};
    /** Which of the two axes, and which part of CCUS, the map is on. */
    const side=()=>theme==='ep'?'ep':'ccus';
    const ccusPart=()=>use==='storage'?'storage':['product','direct','process'].includes(use)?'product':'';
    const usePanel=()=>{
        if(theme!=='ccus')return '';
        const pool=data.areas.filter(r=>r.theme==='ccus'&&(country==='ALL'||r.iso===country));
        const n=k=>pool.filter(r=>k==='ccu'?utilised.includes(r.co2?.use):r.co2?.use===k).length;
        const chip=(k,l)=>`<button type="button" data-area-use="${k}" aria-pressed="${use===k}"><span>${l}</span><b>${n(k)||'–'}</b><small>${!n(k)?'미수록':k==='ccu'?'아래 다섯 가지':['storage','unknown'].includes(k)?'비교용':'건'}</small></button>`;
        return `<div class="rm-stages" role="group" aria-label="CO₂ 사용처">${chip('ccu','CCU 전체')}${Object.entries(uses).map(([k,l])=>chip(k,l)).join('')}</div>
            <p class="rm-small">CO₂를 어디에 쓰는지로 나눴습니다. 계획, 실증, 중단된 사업도 들어 있습니다. 건수는 지도 기록 수이며, 한 사업의 포집 지점과 주입 지점을 따로 셉니다. EOR과 EGR은 원유나 가스를 더 생산하려고 넣는 방식이라 제품 전환과 구분합니다. 제품 전환과 직접 공급은 대표 사례만 골라 실었습니다. 연료, 요소, 온실에 쓴 CO₂는 다시 대기로 나올 수 있어 영구 저장량이 아닙니다.</p>`;
    };
    const preview=(root,coast)=>{
        function paint(){
            const [[west,south],[east,north]]=bounds();
            const height=Math.round(396*(north-south)/(east-west)/Math.cos((north+south)*Math.PI/360));
            const r=current(), list=rows(), x=p=>(p[0]-west)*396/(east-west), y=p=>(north-p[1])*height/(north-south);
            const land=(coast[country]||[]).map(poly=>'M'+poly.map(p=>[x(p).toFixed(1),y(p).toFixed(1)].join(',')).join('L')+'Z').join('');
            const pins=[...list].sort((a,b)=>Number(a===r)-Number(b===r)).map(p=>`<button data-area-pick="${esc(p.id)}" aria-label="${esc(p.name)} · ${title(p)}" aria-pressed="${r===p}" style="left:${x(p.pos)/396*100}%;top:${y(p.pos)/height*100}%;background:rgb(${color(p)})"></button>`).join('');
            root.innerHTML=`${controls()}<div class="atlas"><div><div class="chartmap">
                <svg viewBox="0 0 396 ${height}" width="100%" aria-hidden="true"><path d="${land}" fill="#cfe1db" stroke="#98b7ad" stroke-width=".55"/>
                <g fill="#375a53" font-size="13"><text x="14" y="22">${sea==='all'?countries[country]:zooms[country][sea][0]}</text></g></svg>${pins}</div>
                <small>해안선 Natural Earth · 위치 기관 자료 및 시설 대표점</small></div>
                <div class="atlas-detail">${detail(r)}${unlocated()}<div class="key">${Object.entries(labels).map(([k,v])=>`<span><b style="color:rgb(${colors[k]})">●</b> ${v}</span>`).join('')}</div>${note()}</div></div>`;
        }
        root.onchange=e=>{if(change(e.target))paint();};
        root.onclick=e=>{const id=e.target.closest('[data-area-pick]')?.dataset.areaPick;if(id){pick(id);paint();}};
        paint();
    };
    window.ResourceStudy={install:d=>{data=d;},active:()=>active,toggle:v=>{active=v;},bounds,panel,preview,legend,layer,change,current,pick,focus,setUse,focusUse,side,ccusPart,impact,captureHistory,
        tooltip:r=>`<div class="tooltip-title">${esc(r.name)} · ${title(r)}</div>`};
})();
