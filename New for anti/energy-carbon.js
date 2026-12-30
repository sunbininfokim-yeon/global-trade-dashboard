(() => {
    const fmt=(v,kr=false)=>v.toLocaleString('ko-KR',{minimumFractionDigits:kr?0:2,maximumFractionDigits:kr?0:2});
    function mount(el,data) {
        let key='eua', month='all', index=-1;
        function paint(){
            const kr=key==='kau', m=data.markets[key], list=m.rows, unit=kr?'원':'유로';
            const rows=list.filter(r=>month==='all'||r.date.startsWith(month));
            if(index<0||index>=rows.length)index=rows.length-1;
            const r=rows[index], prices=rows.map(z=>z.price);
            const low=Math.min(...prices), high=Math.max(...prices);
            const x=i=>rows.length===1?300:20+i*560/(rows.length-1);
            const y=v=>high===low?92:158-(v-low)*132/(high-low);
            const coords=rows.map((z,i)=>x(i)+','+y(z.price)).join(' ');
            const series=kr?'한국 KAU26 종가':'EU EUA 경매 낙찰가';
            el.innerHTML=`<div class="carbon-tabs"><button data-market="eua" aria-pressed="${!kr}">EU · EUA</button><button data-market="kau" aria-pressed="${kr}">한국 · KAU26</button>
                <select aria-label="관측 월" data-month-carbon><option value="all">전체 기간</option>${[...new Set(list.map(z=>z.date.slice(0,7)))].reverse().map(v=>`<option ${month===v?'selected':''}>${v}</option>`).join('')}</select></div>
                <h2>${series}</h2><p>${kr?'KRX 공개 화면에서 확인한 과거 5거래일 · 자동 갱신 미연결':'EEX EU ETS1 · 낙찰된 경매만 집계 · 현물 종가와 구분'}</p>
                <div class="carbon-quote"><strong>${fmt(r.price,kr)} ${unit}/tCO₂</strong><span>${r.date}　${kr?'거래량':'낙찰량'} ${fmt(r.volume,true)}톤</span></div>
                <svg width="100%" viewBox="0 0 600 187" role="img" aria-label="${series} 관측 순서별 추이">
                <path d="M20 26H580M20 92H580M20 158H580" stroke="#d7e3e3" fill="none"/>
                <polyline fill="none" stroke="#087a72" stroke-width="2.4" points="${coords}"/>
                <path d="M${x(index)} 19V164" stroke="#8a9b9b" stroke-dasharray="4 4"/>
                <circle cx="${x(index)}" cy="${y(r.price)}" r="6" fill="#07594d" stroke="white" stroke-width="2"/></svg>
                <input aria-label="관측 순서" type="range" min="0" max="${rows.length-1}" value="${index}" style="width:100%">
                <div class="carbon-quote"><small>${rows[0].date}</small><small>관측 순 · ${rows.length}건</small><small>${rows.at(-1).date}</small></div>
                <p>기간 최저 ${fmt(low,kr)} · 최고 ${fmt(high,kr)} ${unit}/tCO₂</p>
                <p><a target="_blank" rel="noopener" href="${kr?'https://ets.krx.co.kr/':'https://www.eex.com/en/market-data/market-data-hub/environmentals-data'}">${kr?'KRX 배출권시장':'EEX 경매 자료'} ↗</a> · 실시간 시세가 아닙니다.</p>`;
            const slider=el.querySelector('input');
            slider.oninput=()=>{
                index=+slider.value;
                const pt=rows[index];
                el.querySelector('strong').textContent=fmt(pt.price,kr)+' '+unit+'/tCO₂';
                el.querySelector('.carbon-quote span').textContent=pt.date+'　'+(kr?'거래량':'낙찰량')+' '+fmt(pt.volume,true)+'톤';
                el.querySelector('circle').setAttribute('cx',x(index));
                el.querySelector('circle').setAttribute('cy',y(pt.price));
                el.querySelector('path:last-of-type').setAttribute('d','M'+x(index)+' 19V164');
            };
            el.querySelector('select').onchange=e=>{month=e.target.value;index=-1;paint();};
            el.querySelectorAll('[data-market]').forEach(btn=>btn.onclick=()=>{key=btn.dataset.market;month='all';index=-1;paint();});
        }
        paint();
    }
    window.EnergyCarbon={mount};
    const host=document.querySelector('[data-energy-carbon]');
    if(host)fetch('/public/data/resource_monitor/ccus_ep.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()})
        .then(d=>{mount(host,d);window.ResourceStudy.install(d);document.querySelector('#carbon-impact').innerHTML=window.ResourceStudy.impact();})
        .catch(()=>{host.textContent='탄소시장 자료를 불러오지 못했습니다.';});
})();
