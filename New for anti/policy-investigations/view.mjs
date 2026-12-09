import {CHECKED_ON,INDEX_CHECKED_ON,INDEX_URL,INVESTIGATIONS,INITIATION_PERIODS,listInvestigations,investigation,relatedInvestigations,upcoming,easternCalendarDay,searchInvestigation,matchesPeriod} from './catalog.mjs?v=7';
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const link=(url,label)=>`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`;
const labels={confirmed:'확인',scheduled:'예정',unknown:'근거 미확인',partial:'일부 확인',suspended:'유예'};
let stylePromise;
let nextLinkedEconomy;
// Preserve list position and search when returning from a case detail.
const listState={filter:'tracking',period:'all',query:'',page:1};
export function prepare(){
  return stylePromise ||= new Promise((resolve,reject)=>{
    const el=document.createElement('link');el.rel='stylesheet';el.href=new URL('./style.css?v=4',import.meta.url).href;
    el.onload=resolve;el.onerror=()=>{el.remove();stylePromise=null;reject(new Error('통상조사 스타일을 불러오지 못했습니다.'));};document.head.appendChild(el);
  });
}
export const titleFor=id=>investigation(id)?.title || '통상조사 · USTR';
function rail(title,steps){return `<section class="ui-track"><h3>${title}</h3><ol>${steps.map(s=>`<li class="ui-step is-${s.state}"><b>${esc(s.label)}</b><span>${esc(labels[s.state])}${s.date?' · '+esc(s.date):''}</span>${s.source?link(s.source,'근거'):''}</li>`).join('')}</ol></section>`;}
function card(c, asOf){
  const next=upcoming(c, asOf)[0];
  return `<button type="button" class="ui-card" data-ui-case="${c.id}"><span class="ui-card-meta">301조 · ${esc(c.economies)}</span><strong>${esc(c.title)}</strong><span class="ui-badge is-${c.group}">${esc(c.status)}</span><span class="ui-summary">${esc(c.summary)}</span><span class="ui-tags">${c.sectors.slice(0,4).map(s=>`<span>${esc(s)}</span>`).join('')}</span><span class="ui-card-foot">${next?`${next.date === asOf ? '오늘 일정' : '다음 일정'} ${esc(next.date)} · ${esc(next.label)}`:'다음 공식 일정 미확인'}<br>최근 수록 근거 ${esc(c.updated||'문서 날짜 미확인')}</span><span class="ui-open">상세 현황 →</span></button>`;
}
export function listMarkup({filter='tracking',period='all',query='',page=1,asOf=easternCalendarDay()}={}){
  const searched = listInvestigations(filter).filter(c => matchesPeriod(c, period))
    .map(c => ({ c, result: searchInvestigation(c, query) }));
  const rows = searched.filter(({ result }) => result.matches).map(({ c }) => c);
  const empty = searched.some(({ result }) => result.countryNoticeMismatch)
    ? '같은 경제체의 공고에서 국가와 문서번호·도켓이 일치하는 결과가 없습니다.'
    : '검색 조건에 맞는 수록 사건 없음';
  const pages=Math.max(1,Math.ceil(rows.length/6)),current=Math.max(1,Math.min(page,pages));
  return `<div class="ui-investigations"><header class="ui-heading"><div><p class="ui-eyebrow">정책 · 미국</p><h2 tabindex="-1">통상조사 <span>USTR</span></h2><p>301조 조사 쟁점과 현재 단계, 다음 공식 일정</p></div><small>공식 목록 대조 ${INDEX_CHECKED_ON}</small></header>
    <nav class="ui-filters" aria-label="통상조사 상태">${[['tracking','최근 조사·후속확인'],['measures','최근 조치·유예'],['history','과거 개시 사건'],['petitions','청원·철회'],['all','전체']].map(([id,label])=>`<button type="button" data-ui-filter="${id}" aria-pressed="${id===filter}">${label} <span>${listInvestigations(id).length}</span></button>`).join('')}</nav>
    <div class="ui-list-controls">
      <label class="ui-search">사건 검색<input type="search" data-ui-search aria-label="USTR 조사 검색" maxlength="120" value="${esc(query)}" placeholder="국가·쟁점·이력·문서번호"></label>
      <label class="ui-period">조사 개시 시기<select data-ui-period>${INITIATION_PERIODS.map(option=>`<option value="${option.id}"${period===option.id?' selected':''}>${option.label}</option>`).join('')}</select></label>
    </div>
    <p class="ui-muted">선택한 분류와 개시 시기 안에서 제목·국가·산업·쟁점·수록 이력·문서명·도켓을 검색합니다. 공백·쉼표로 나눈 단어는 모두 일치해야 합니다. 임베딩·원문 전체 검색은 아닙니다. 청원 등 개시일이 확인되지 않은 항목은 ‘개시 시기 전체’에 표시됩니다.</p><p class="ui-count" role="status">${rows.length}개 항목</p>
    <div class="ui-grid">${rows.slice((current-1)*6,current*6).map(c=>card(c,asOf)).join('') || `<p class="ui-empty">${empty}</p>`}</div>
    ${pages>1?`<nav class="ui-pages" aria-label="조사 목록 페이지">${Array.from({length:pages},(_,i)=>`<button type="button" data-ui-page="${i+1}" aria-current="${current===i+1?'page':'false'}">${i+1}</button>`).join('')}</nav>`:''}
    <footer class="ui-note">공식 301조 목록 ${INVESTIGATIONS.length}개 항목을 수록했습니다. 여러 경제체 조사를 묶은 사건군이 있으며, 과거 개시는 종결과 같은 뜻이 아닙니다. 수동 검증 자료이며 자동 갱신은 아직 연결되지 않았습니다. 사건별 확인일은 상세 화면에 표시합니다. ${link(INDEX_URL,'USTR 전체 사건 목록')}</footer></div>`;
}
function scheduleItems(dates, asOf) {
  return `<ul class="ui-dates">${dates.map(({ date, label, source }) => `<li><time datetime="${esc(date)}">${esc(date)}</time><div>${date === asOf ? '오늘 · ' : ''}${esc(label)}<br>${link(source,'공식 일정 근거')}</div></li>`).join('')}</ul>`;
}

function countriesMarkup(c, query, economy) {
  if (!c.countries?.length) return '';
  if (c.tariffSource || c.countries.some(country => country.filing)) {
    const selected = c.countries.some(country => country.name === economy)
      ? economy : searchInvestigation(c, query).country || '한국';
    return `<section class="ui-section ui-country-choice"><h3>경제체별 조사·조치 현황</h3>
      <p class="ui-muted">${esc(c.countryContext)}</p>
      <label class="ui-period">경제체 선택 <select data-ui-country>${c.countries.map(({name}) =>
        `<option value="${esc(name)}"${name === selected ? ' selected' : ''}>${esc(name)}</option>`).join('')}</select></label>
      ${c.countries.map(country => countryDetail(country, c.tariffSource, c.tariffPdf, selected)).join('')}
    </section>`;
  }
  return `<section class="ui-section"><h3>경제체별 조사·조치 현황</h3><p class="ui-muted">${esc(c.countryContext)}</p><div class="ui-country-grid">${c.countries.map(({ name, state, date, source, report, proposal, filing }) => `<div><b>${esc(name)}</b><span>${esc(state)}${date ? ` · <time datetime="${esc(date)}">${esc(date)}</time>` : ''}</span><div class="ui-country-sources">${report ? link(report,`${name} 판정 보고서`) : ''}${proposal ? link(proposal,`${name} 조치안`) : ''}${filing ? link(filing.url,`사전 공개 ${filing.number}`) : ''}${source ? link(source,`${name} 종료 공고`) : ''}</div></div>`).join('')}</div></section>`;
}

function countryDetail(country, tariffSource, tariffPdf, selected) {
  const {name, state, date, report, proposal, filing, tariff} = country;
  const field = (label,value) => `<div><dt>${esc(label)}</dt><dd>${value}</dd></div>`;
  const time = (value) => `<time datetime="${esc(value)}">${esc(value)}</time>`;
  let fields = '';
  let sources = '';
  if (filing) {
    const {schedule, commentDocket, hearingDocket, conflictingHearingDocket} = filing;
    const hearing = conflictingHearingDocket
      ? `공고 내 불일치 · ADDRESSES ${esc(hearingDocket)} / VIII절 ${esc(conflictingHearingDocket)}. 신청 전 USTR 포털 확인`
      : esc(hearingDocket);
    fields = field('관보 발행일', time(filing.date)) +
      field('제안 세율과 방식', esc(filing.proposal)) +
      field('대안·조정 조건', esc(filing.alternative)) +
      field('품목 예외', esc(filing.exemptions)) +
      field('서면 의견 마감', `${time(schedule.commentsBy)} · ${esc(commentDocket)}`) +
      field('공청회 신청 마감', `${time(schedule.hearingRequestsBy)} · ${hearing}`) +
      field('공청회 시작 예정', `${time(schedule.hearingStarts)} · 오전 10시 미국 동부시간`) +
      field('최종 조치 · 발효일', '미확인');
    sources = [
      link(filing.url, `발행본 ${filing.number}`), link(filing.pdf, '공식 PDF·품목 부속서'), link(report, '판정 보고서'),
      link(proposal, 'USTR 조치안'), link('https://comments.ustr.gov/s/', 'USTR 의견 제출 포털'),
    ].join(' · ');
  } else if (tariff) {
    const formula = tariff.method === 'mfn-total'
      ? `MFN 세율이 ${tariff.rate}% 미만이면 차액을 부과하고, 그 이상이면 이 조치의 추가관세는 0%입니다.`
      : `예외에 해당하지 않는 물품에 이 조치의 ${tariff.rate}%를 추가합니다.`;
    fields = field('통관 적용일', `${time(date)} · 오전 12시 1분 미국 동부시간`) +
      field('세율 적용 방식', esc(formula)) +
      field('품목 예외', `부속서 I · 부속서 II Part ${esc(tariff.annexes.join('·'))}`) +
      (tariff.textileTrq ? field('섬유·의류 TRQ', '7월 공고에 후속 도입 방침 명시 · 별도 시행 공고 확인') : '');
    sources = `${link(tariffSource, '발행본 2026-15181')} · ${link(tariffPdf, '공식 PDF·품목 부속서')}`;
  } else {
    fields = field('조치안 · 일정', '14개 경제체 발표에 포함되지 않음');
  }
  return `<div class="ui-country-panel" data-ui-country-panel="${esc(name)}"${name === selected ? '' : ' hidden'}><h4>${esc(name)} · ${esc(state)}</h4><dl>${fields}</dl>${sources ? `<p>${sources}</p>` : ''}</div>`;
}

export function detailMarkup(id, { asOf = easternCalendarDay(), query = '', economy } = {}){
  const c=investigation(id);
  if(!c)return `<div class="ui-investigations"><button type="button" data-ui-back>← 조사 목록</button><h2 tabindex="-1">수록되지 않은 사건</h2><p>사건 주소를 확인하거나 목록에서 선택하세요.</p></div>`;
  const dates=upcoming(c,asOf);
  const past=c.deadlines.filter(d=>d.date<asOf).sort((a,b)=>b.date.localeCompare(a.date));
  return `<article class="ui-investigations"><button type="button" class="ui-back" data-ui-back>← 조사 목록</button><header class="ui-heading"><div><p class="ui-eyebrow">USTR · 1974년 무역법 301조</p><h2 tabindex="-1">${esc(c.title)}</h2><p>${esc(c.economies)} · ${c.initiated?'개시 '+c.initiated:'조사 개시일 미확인'}</p></div><span class="ui-badge is-${c.group}">${esc(c.status)}</span></header><p class="ui-lead">${esc(c.summary)}</p>
    <div class="ui-facts"><section><h3>조사 결과·쟁점</h3><p>${esc(c.finding)}</p></section><section><h3>조치 현황</h3><p>${esc(c.action)}</p></section></div>
    ${rail('조사 절차',c.investigation)}${rail('조치 절차',c.measures)}
    <section class="ui-section"><h3>다음 공식 일정</h3>${dates.length?scheduleItems(dates,asOf):'<p class="ui-muted">확인한 다음 일정 없음</p>'}
    ${past.length?`<details><summary>지난 공고 일정 · 후속 확인 필요 (${past.length})</summary>${scheduleItems(past,asOf)}</details>`:''}
    <p class="ui-muted">미국 동부 날짜 기준 · 공청회 개최, 조치 발효 및 유예 연장은 후속 공식 자료에서 확인합니다.</p></section>
    ${countriesMarkup(c, query, economy)}
    <section class="ui-section"><h3>확인 이력</h3><ol class="ui-timeline">${c.events.map(e=>`<li><time>${e.date}</time><span>${esc(e.label)} · ${link(e.source,'원문')}</span></li>`).join('') || '<li>확인된 사건 날짜 없음 · 자료 확인일을 개시일로 대체하지 않음</li>'}</ol></section>
    ${relatedMarkup(id)}
    <section class="ui-section"><h3>공식 자료·도켓</h3><ul>${c.documents.map(d=>`<li>${link(d.url,d.label)} <small>${esc(d.date||'문서 날짜 미확인')}</small></li>`).join('')}</ul><p>${c.dockets.length?c.dockets.map(d=>`<code>${esc(d)}</code>`).join(' '):'개별 도켓 번호는 연결한 공식 원문에서 확인'}</p></section>
    <details class="ui-section"><summary>범위·해석 참고</summary><ul>${c.limits.map(s=>`<li>${esc(s)}</li>`).join('')}</ul><p>제안·조치·시행을 구분한 자료입니다. 기업별 적용·HTS 범위·예외·최신 변경 확인을 거쳐야 하며 이 화면은 관세 계산값을 변경하지 않습니다.</p></details><footer class="ui-note">공식 자료 확인 ${c.checkedOn||CHECKED_ON} · 최근 수록 근거 ${esc(c.updated||'문서 날짜 미확인')} · ${link(c.url,'USTR 사건 페이지')}</footer></article>`;
}
function relatedMarkup(id) {
  const related = relatedInvestigations(id);
  if (!related.length) return '';
  return `<section class="ui-section" aria-labelledby="ustr-related-title">
    <h3 id="ustr-related-title">관련 조사</h3>
    <p class="ui-muted">공식 문서의 연결 또는 공통 쟁점을 기준으로 선정했습니다. 각 사건의 조사 범위와 조치는 상세 화면에서 확인할 수 있습니다.</p>
    <ul class="ui-related-grid">${related.map(({ case: other, kind, reason, source, economy, stages }) => `<li class="ui-related-item">
      <small>${kind === 'documented' ? '공식 문서에 명시된 연결' : '쟁점 비교'} · ${esc(economy || other.economies)}</small>
      <button type="button" data-ui-case="${esc(other.id)}"${economy ? ` data-ui-economy="${esc(economy)}"` : ''}>${esc(other.title)}${economy ? ` · ${esc(economy)}` : ''} →</button>
      ${stages ? `<p>${stages.map(esc).join(' / ')}</p>` : ''}
      <p>${esc(reason)}</p>
      ${link(source, '비교 근거')}
    </li>`).join('')}</ul>
  </section>`;
}
export function markup(id) {
  const economy = nextLinkedEconomy && nextLinkedEconomy.id === id ? nextLinkedEconomy.name : undefined;
  nextLinkedEconomy = null;
  return id ? detailMarkup(id, {query:listState.query, economy}) : listMarkup(listState);
}
export function mount(root,{id,navigate}={}){
  const controller=new AbortController(),state=listState;
  root.addEventListener('click',event=>{
    const el=event.target.closest('button');if(!el||!root.contains(el))return;
    if(el.hasAttribute('data-ui-case')){
      const {uiCase, uiEconomy} = el.dataset;
      nextLinkedEconomy = uiEconomy ? {id:uiCase, name:uiEconomy} : null;
      navigate?.('investigations',uiCase);
      return;
    }
    if(el.hasAttribute('data-ui-back')){navigate?.('investigations');return;}
    if(el.hasAttribute('data-ui-filter')){if(!['tracking','measures','history','petitions','all'].includes(el.dataset.uiFilter))return;state.filter=el.dataset.uiFilter;state.page=1;}
    else if(el.hasAttribute('data-ui-page'))state.page=Math.max(1,Number(el.dataset.uiPage)||1);else return;
    root.innerHTML=listMarkup(state);root.querySelector(`[data-ui-filter="${state.filter}"]`)?.focus({preventScroll:true});
  },{signal:controller.signal});
  root.addEventListener('input',event=>{const el=event.target;if(!el.hasAttribute('data-ui-search'))return;state.query=el.value.slice(0,120);state.page=1;const cursor=el.selectionStart;root.innerHTML=listMarkup(state);const input=root.querySelector('[data-ui-search]');input?.focus({preventScroll:true});if(cursor!=null)try{input.setSelectionRange(cursor,cursor);}catch{}},{signal:controller.signal});
  root.addEventListener('change', event => {
    const select = event.target;
    if (select.hasAttribute('data-ui-country')) {
      for (const panel of root.querySelectorAll('[data-ui-country-panel]')) {
        panel.hidden = panel.dataset.uiCountryPanel !== select.value;
      }
      return;
    }
    if (!select.hasAttribute('data-ui-period')) return;
    state.period = select.value;
    state.page = 1;
    root.innerHTML = listMarkup(state);
    root.querySelector('[data-ui-period]')?.focus({ preventScroll: true });
  }, { signal: controller.signal });
  if(id)root.querySelector('h2')?.focus({preventScroll:true});
  return ()=>controller.abort();
}
