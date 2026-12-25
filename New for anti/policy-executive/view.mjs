// 정책 › 미국 › 행정부: 부처별 보고서·지시·규제·의회·예산.
// Data: public/data/us_executive/*.json (scripts/us_executive/build.py). No policy API needed.
const BASE = '/public/data/us_executive';
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = v => /^https:\/\//i.test(v || '') ? v : '';
const ext = (url, label) => safeUrl(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>` : '';
const KIND = {eo:'행정명령', memo:'각서', determination:'결정', proclamation:'포고', notice:'통지', order:'명령', other:'대통령 문서',
  rule:'최종규칙', proposed:'규칙안'};
const ruleKind = k => k === 'notice' ? '공고' : (KIND[k] || k);
const ROLE = {directed:'지시 대상', consulted:'협의 기관', mentioned:'언급'};
const ORIGIN = {cmr:'의회 제출 의무 보고서', oversight:'감찰관 보고서', record:'의회 제출 보고서'};
const ABSTRACT = {feed:'발행기관 요약', page:'발표문 첫머리', description:'페이지 설명', pdf:'보고서 본문 발췌', tables:'수록 표 목록', record:'의회기록 접수 문구', catalogue:'발행기관 초록', 'federal register':'연방관보 초록'};
const PAGE = 12;
const topicChoice = new Map(); // 첫 화면에서 고른 주제를 부처 화면으로 넘긴다.

let indexData = null, ordersPromise = null, stylePromise = null;
const deptCache = new Map();

async function json(name) {
  const res = await fetch(`${BASE}/${name}_v1.json`, {cache: 'no-cache'});
  if (!res.ok) throw new Error(`${name} (${res.status})`);
  return res.json();
}
function loadStyle() {
  return stylePromise ||= new Promise((resolve, reject) => {
    const el = document.createElement('link');
    el.rel = 'stylesheet'; el.href = new URL('./style.css?v=2', import.meta.url).href;
    el.onload = resolve;
    el.onerror = () => { el.remove(); stylePromise = null; reject(new Error('행정부 화면 스타일을 불러오지 못했습니다.')); };
    document.head.appendChild(el);
  });
}
export async function prepare() {
  const [data] = await Promise.all([indexData || json('index'), loadStyle()]);
  indexData = data;
}
export const departmentFor = key => indexData?.departments.find(d => d.id === key || d.agency_ids.includes(key))
  || (indexData?.focus || []).find(d => d.id === key) || null;
export const titleFor = key => departmentFor(key)?.name_ko || '부처';
export async function loadDepartment(key) {
  await prepare();
  const dept = departmentFor(key);
  if (!dept) return null;
  if (!deptCache.has(dept.id)) deptCache.set(dept.id, json(dept.id).catch(err => { deptCache.delete(dept.id); throw err; }));
  return deptCache.get(dept.id);
}

export function usd(value) {
  if (!Number.isFinite(value)) return '-';
  const sign = value < 0 ? '−' : '', abs = Math.abs(value);
  if (abs >= 1e12) return `${sign}$${(abs / 1e12).toFixed(2)}조`;
  if (abs >= 1e8) return `${sign}$${Math.round(abs / 1e8).toLocaleString('ko-KR')}억`;
  return `${sign}$${Math.round(abs / 1e4).toLocaleString('ko-KR')}만`;
}
// 음수·0 기준값에서는 증감률이 뜻을 잃는다.
export const change = (value, prior) => prior > 0 && value >= 0 ? `${value >= prior ? '+' : '−'}${Math.abs((value / prior - 1) * 100).toFixed(1)}%` : '';

const name = id => indexData?.departments.find(d => d.id === id)?.name_ko || id;
const chips = depts => `<span class="ux-chips">${depts.map(d => `<button type="button" class="ux-chip is-${esc(d.role)}" data-ux-dept="${esc(d.dept)}" title="${esc(ROLE[d.role] || '')}">${esc(name(d.dept))}</button>`).join('')}</span>`;
const heading = row => `<strong class="ux-title">${esc(row.title_ko || row.title)}</strong>${row.title_ko ? `<span class="ux-original" lang="en">${esc(row.title)}</span>` : ''}`;
const none = text => `<p class="ux-empty">${esc(text)}</p>`;
const stamp = value => value ? new Date(value).toLocaleString('ko-KR', {timeZone:'Asia/Seoul', month:'numeric', day:'numeric', hour:'2-digit', minute:'2-digit'}) : '미확인';

function bodyText(row, original, label) {
  if (!original) return `<p class="ux-muted">초록을 확보하지 못했습니다. 원문에서 확인하세요.</p>`;
  if (!row.body_ko) return `<p class="ux-body" lang="en">${esc(original)}</p><p class="ux-muted">${esc(label)}</p>`;
  return `<p class="ux-body">${esc(row.body_ko)}</p><details class="ux-source"><summary>AI 번역 · 영어 원문 보기</summary><p lang="en">${esc(original)}</p><p class="ux-muted">${esc(label)}</p></details>`;
}

/* ------------------------------------------------------------ landing */

export function boardMarkup({type = '', side = 'house'} = {}, data = indexData) {
  const rows = data.latest_reports.filter(r => !type || (type === 'flagship' ? r.flagship : r.type === type));
  const decisions = side === 'congress' ? data.laws : data.decisions;
  const tile = d => `<button type="button" class="ux-dept" data-ux-dept="${esc(d.id)}">
      <strong>${esc(d.name_ko)}</strong><small lang="en">${esc(d.name_en)}</small>
      <dl><div><dt>보고서</dt><dd>${d.counts.reports}</dd></div><div><dt>백악관 지시</dt><dd>${d.counts.directives}</dd></div><div><dt>규제</dt><dd>${d.counts.rules}</dd></div><div><dt>법안·법률</dt><dd>${d.counts.legislation}</dd></div></dl></button>`;
  const focusCard = f => {
    const id = f.dept || f.id;
    return `<section class="ux-panel ux-focus"><h3><button type="button" class="ux-focus-name" data-ux-dept="${esc(id)}">${esc(f.name_ko)} <span>${f.counts.reports}건 →</span></button></h3>
      <div class="ux-topics">${f.topics.map(t => `<button type="button" data-ux-dept="${esc(id)}" data-ux-topic="${esc(t.id)}">${esc(t.name_ko)} <span>${t.count}</span></button>`).join('')}</div>
      <p class="ux-muted">최근 보고서 ${esc(f.latest_report || '미확인')} · 자동 수집 출처 ${f.sources.total}곳${f.sources.failed ? ` (이번 실패 ${f.sources.failed}곳)` : ''}</p></section>`;
  };
  const failed = ['directives','rules','legislation','reports'].filter(k => data.status[k]?.error);
  const labels = {directives:'대통령 지시', rules:'연방관보 규제', legislation:'의회', reports:'보고서'};
  return `<div class="ux">
    <header class="ux-head"><h2>부처별 보고서와 정책 영향</h2><small>수집 ${esc(stamp(data.generated_at))} KST</small></header>
    ${failed.length ? `<p class="ux-warn">${esc(failed.map(k => labels[k]).join('·'))} 수집이 이번에 실패해 이전 결과를 표시합니다.</p>` : ''}
    ${data.focus?.length ? `<h3 class="ux-section">중심 분야</h3><div class="ux-cols ux-focuses">${data.focus.map(focusCard).join('')}</div><h3 class="ux-section">전체 부처</h3>` : ''}
    <div class="ux-depts">${data.departments.map(tile).join('')}</div>
    <div class="ux-cols">
      <section class="ux-panel"><h3>최근 보고서</h3>
        <div class="ux-filters" role="group" aria-label="보고서 분류">${typeFilters(data.latest_reports, type)}</div>
        <ul class="ux-list">${rows.slice(0, PAGE).map(r => `<li><p class="ux-meta"><time>${esc(r.date)}</time><button type="button" class="ux-chip" data-ux-dept="${esc(r.dept)}">${esc(name(r.dept))}</button><span>${esc(r.series || data.report_types[r.type])}</span></p>
          <a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${esc(r.title_ko || r.title)} ↗</a></li>`).join('') || `<li>${none('이 분류의 보고서가 없습니다.')}</li>`}</ul></section>
      <section class="ux-panel"><h3>최근 결정과 영향 부처</h3>
        <div class="ux-filters" role="group" aria-label="결정 주체">${[['house','백악관'],['congress','의회']].map(([k, l]) => `<button type="button" data-ux-side="${k}" aria-pressed="${k === side}">${l}</button>`).join('')}</div>
        <ul class="ux-list">${decisions.slice(0, PAGE).map(r => `<li><p class="ux-meta"><time>${esc(r.date)}</time><span>${esc(side === 'congress' ? (r.law ? `P.L. ${r.law}` : data.stages[r.kind]) : r.eo_number ? `EO ${r.eo_number}` : KIND[r.kind])}</span>${r.money ? '<span class="ux-money">예산 문구</span>' : ''}${r.rules ? `<span>후속 규제 ${r.rules}</span>` : ''}</p>
          ${r.eo_number || side === 'congress' ? `<button type="button" class="ux-row-link" data-ux-open="${r.eo_number ? 'eo' : 'bill'}" data-ux-id="${esc(r.eo_number || r.id)}">${esc(r.title_ko || r.title)}</button>` : `<a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${esc(r.title_ko || r.title)} ↗</a>`}
          ${chips(r.depts)}</li>`).join('') || `<li>${none('수집된 결정이 없습니다.')}</li>`}</ul></section>
    </div>
    <p class="ux-muted">영향 부처는 공식 원문이 부처나 소속기관을 이름으로 부른 경우에만 연결합니다. 진한 표시는 지시 대상, 옅은 표시는 협의·언급입니다.</p></div>`;
}

function typeFilters(rows, active) {
  const count = {};
  for (const r of rows) count[r.type] = (count[r.type] || 0) + 1;
  const flagship = rows.filter(r => r.flagship).length;
  return [['', '전체', rows.length], ...(flagship ? [['flagship', '주요 보고서', flagship]] : []),
    ...Object.entries(indexData.report_types).filter(([k]) => count[k]).map(([k, l]) => [k, l, count[k]])]
    .map(([k, l, n]) => `<button type="button" data-ux-type="${k}" aria-pressed="${k === active}">${esc(l)} <span>${n}</span></button>`).join('');
}

/* --------------------------------------------------------- department */

function topicFilters(data, active) {
  return [['', '전체', data.reports.length], ...data.topics.map(t => [`topic:${t.id}`, t.name_ko, t.count])]
    .map(([k, l, n]) => `<button type="button" data-ux-type="${esc(k)}" aria-pressed="${k === active}">${esc(l)} <span>${n}</span></button>`).join('');
}
function sourcesMarkup(sources) {
  if (!sources?.length) return '';
  const failed = sources.filter(s => !s.ok).length;
  return `<details class="ux-feeds"><summary>자동 수집 출처 ${sources.length}곳${failed ? ` · 이번 실패 ${failed}곳` : ' · 모두 정상'}</summary><p class="ux-muted">하루 두 번 확인합니다. 실패한 출처는 이전에 모은 보고서를 그대로 보여 줍니다.</p>
    <ul>${sources.map(s => `<li><span class="${s.ok ? '' : 'ux-money'}">${s.ok ? '정상' : '실패'}</span> ${ext(s.url, s.name) || esc(s.name)}${s.ok ? ` <span class="ux-muted">목록 ${s.count}건</span>` : ''}</li>`).join('')}</ul></details>`;
}

const reportCard = (r, data) => `<article class="ux-card"><p class="ux-meta"><time>${esc(r.date || (r.origin === 'current' ? '수시 갱신' : '날짜 미확인'))}</time>${data?.kind === 'focus' ? `<button type="button" class="ux-chip" data-ux-dept="${esc(r.dept)}">${esc(name(r.dept))}</button>` : ''}${data?.topics ? `<span>${esc(data.topics.find(t => t.id === r.topic)?.name_ko || '')}</span>` : ''}<span class="ux-badge">${esc(r.series || indexData.report_types[r.type])}</span><span>${esc([ORIGIN[r.origin], r.publisher].filter(Boolean).join(' · '))}</span></p>
  ${heading(r)}${bodyText(r, r.abstract, ABSTRACT[r.abstract_source] || '')}<p class="ux-links">${r.origin === 'record' ? `${ext(r.url, '의회기록')}<span class="ux-muted">의회기록에는 제출 사실만 실리고 보고서 원문은 없습니다.</span>` : ext(r.url, '원문')}${r.pdf_url ? ext(r.pdf_url, 'PDF') : ''}</p></article>`;

const money = clauses => clauses?.length ? `<div class="ux-clauses"><b>예산 관련 문구</b>${clauses.map(c => `<p lang="en">${esc(c.text)}</p>`).join('')}</div>` : '';
const evidence = r => `<blockquote class="ux-quote" lang="en">${esc(r.evidence)}</blockquote>`;
const others = r => r.others?.length ? `<p class="ux-with">함께 영향 ${r.others.map(id => `<button type="button" class="ux-chip" data-ux-dept="${esc(id)}">${esc(name(id))}</button>`).join('')}</p>` : '';

const role = r => r.role ? `<span class="ux-role is-${esc(r.role)}">${esc(ROLE[r.role])}</span>` : '';

const directiveCard = r => `<article class="ux-card"><p class="ux-meta"><time>${esc(r.signed)}</time><span class="ux-badge">${r.eo_number ? `EO ${r.eo_number}` : esc(KIND[r.kind])}</span>${role(r)}</p>
  ${heading(r)}${evidence(r)}${money(r.budget)}${r.notes ? `<p class="ux-muted" lang="en">${esc(r.notes)}</p>` : ''}${others(r)}
  <p class="ux-links">${r.eo_number ? `<button type="button" data-ux-open="eo" data-ux-id="${r.eo_number}">명령 상세${r.rules ? ` · 후속 규제 ${r.rules}건` : ''}</button>` : ''}${ext(r.url, '연방관보')}</p></article>`;

const ruleCard = r => `<article class="ux-card"><p class="ux-meta"><time>${esc(r.published)}</time><span class="ux-badge">${esc(ruleKind(r.kind))}</span>${r.significant ? '<span>중요 규제</span>' : ''}<span lang="en">${esc((r.agencies || []).slice(-1)[0] || '')}</span></p>
  ${heading(r)}${bodyText(r, r.abstract, '연방관보 초록')}
  <p class="ux-meta">${r.effective ? `<span>시행 ${esc(r.effective)}</span>` : ''}${r.comments_close ? `<span>의견 마감 ${esc(r.comments_close)}</span>` : ''}</p>
  <p class="ux-links">${r.orders.map(n => `<button type="button" data-ux-open="eo" data-ux-id="${n}">근거 EO ${n}</button>`).join('')}${ext(r.url, '연방관보')}</p></article>`;

const billCard = r => `<article class="ux-card"><p class="ux-meta"><time>${esc(r.date)}</time><span class="ux-badge">${esc(r.law ? `P.L. ${r.law}` : indexData.stages[r.stage])}</span>${role(r)}</p>
  ${heading(r)}${r.basis === 'crs_summary' ? `${r.body_ko ? `<p class="ux-body">${esc(r.body_ko)}</p>` : ''}${evidence(r)}` : '<p class="ux-muted">의회조사국 요약이 아직 없어 법안 제목으로 연결했습니다.</p>'}${money(r.budget)}${others(r)}
  <p class="ux-links"><button type="button" data-ux-open="bill" data-ux-id="${esc(r.id)}">법안 상세</button>${ext(r.url, 'Congress.gov')}</p></article>`;

function budgetMarkup(b) {
  if (!b) return none('이 기관은 예산 자료에 별도 항목이 없습니다.');
  const block = (label, p, note) => `<div class="ux-budget"><h4>${esc(label)}</h4><p><b>${usd(p.value)}</b> <span>${esc(change(p.value, p.prior))}</span></p><small>${esc(note)} ${usd(p.prior)}</small></div>`;
  const p = b.proposal, movers = p?.discretionary?.movers || [];
  return `<div class="ux-budgets">${b.actual ? block(`FY${b.actual.fy} 지출 실적${b.actual.complete ? '' : ` (${b.actual.through}까지)`}`, b.actual, '전년') : ''}
    ${p?.discretionary ? block(`FY${p.fy} 정부안 · 재량지출`, p.discretionary, `FY${p.baseline_fy} 추정`) : ''}${p?.mandatory ? block(`FY${p.fy} 정부안 · 의무지출`, p.mandatory, `FY${p.baseline_fy} 추정`) : ''}</div>
    ${movers.length ? `<h4>재량지출 변화가 큰 조직</h4><div class="ux-table"><table><thead><tr><th>조직</th><th>FY${p.baseline_fy} 추정</th><th>FY${p.fy} 정부안</th><th>증감</th></tr></thead><tbody>${movers.map(m => `<tr><td lang="en">${esc(m.name)}</td><td>${usd(m.prior)}</td><td>${usd(m.value)}</td><td>${m.value >= m.prior ? '+' : ''}${usd(m.value - m.prior)}</td></tr>`).join('')}</tbody></table></div>` : ''}
    <p class="ux-muted">실적은 재무부 월간재정보고(MTS), 정부안은 백악관 예산관리국(OMB) 자료이며 모두 지출(outlays) 기준입니다. 의회가 확정한 예산이 아닙니다.</p>
    <p class="ux-links"><button type="button" data-ux-open="budget">예산 화면 열기</button></p>`;
}

const TABS = [['reports','보고서'], ['directives','백악관 지시'], ['rules','연방관보 규제'], ['legislation','의회 법안·법률'], ['budget','예산']];
const TAB_FILTERS = {
  directives: [['', '전체'], ['directed', '지시 대상'], ['money', '예산 문구']],
  rules: [['', '전체'], ['order', '행정명령 후속'], ['final', '최종규칙'], ['proposed', '규칙안']],
  legislation: [['', '전체'], ['law', '법률'], ['open', '심사 중'], ['money', '예산 문구']],
};
export function filterRows(tab, rows, key) {
  if (!key) return rows;
  if (key.startsWith('topic:')) return rows.filter(r => `topic:${r.topic}` === key);
  const test = {
    reports: r => key === 'flagship' ? r.flagship : r.type === key,
    directives: r => key === 'money' ? r.budget.length : r.role === key,
    rules: r => key === 'order' ? r.orders.length : key === 'final' ? r.kind === 'rule' : r.kind === 'proposed',
    legislation: r => key === 'money' ? r.budget.length : key === 'law' ? r.stage === 'enacted' : r.stage !== 'enacted',
  }[tab];
  return rows.filter(test);
}
export function departmentMarkup(data, {tab = 'reports', filter = '', shown = PAGE} = {}) {
  const focus = data.kind === 'focus', tabs = focus ? TABS.filter(([k]) => k !== 'budget') : TABS;
  const cards = {reports: reportCard, directives: directiveCard, rules: ruleCard, legislation: billCard};
  let body;
  if (tab === 'budget') body = budgetMarkup(data.budget);
  else {
    const all = data[tab], rows = filterRows(tab, all, filter);
    const filters = tab === 'reports' ? (data.topics ? topicFilters(data, filter) : typeFilters(all, filter))
      : TAB_FILTERS[tab].filter(([k]) => !(focus && k === 'directed')).map(([k, l]) => `<button type="button" data-ux-type="${k}" aria-pressed="${k === filter}">${l} <span>${filterRows(tab, all, k).length}</span></button>`).join('');
    const total = data.counts[tab];
    body = `<div class="ux-filters" role="group" aria-label="분류">${filters}</div>
      ${total > all.length ? `<p class="ux-muted">전체 ${total}건 중 최근 ${all.length}건</p>` : ''}
      <div class="ux-cards">${rows.slice(0, shown).map(r => cards[tab](r, data)).join('') || none('이 조건에 맞는 항목이 없습니다.')}</div>
      ${rows.length > shown ? `<button type="button" class="ux-more" data-ux-more>더 보기 (${rows.length - shown})</button>` : ''}${tab === 'reports' ? sourcesMarkup(data.sources) : ''}`;
  }
  return `<div class="ux"><header class="ux-head"><h2>${esc(data.name_ko)} <span lang="en">${esc(data.name_en)}</span></h2><small>수집 ${esc(stamp(data.generated_at))} KST</small></header>
    <div class="ux-tabs" role="tablist">${tabs.map(([k, l]) => `<button type="button" role="tab" data-ux-tab="${k}" aria-selected="${k === tab}">${l}${k === 'budget' ? '' : ` <span>${data.counts[k]}</span>`}</button>`).join('')}</div>
    <div role="tabpanel">${body}</div></div>`;
}

/* ------------------------------------------------------- order detail */

export function orderMarkup(order) {
  if (!order) return '';
  return `<div class="ux"><section class="ux-panel"><h3>부처별 영향</h3>
    ${order.depts.length ? order.depts.map(d => `<div class="ux-impact"><p class="ux-meta"><button type="button" class="ux-chip is-${esc(d.role)}" data-ux-dept="${esc(d.dept)}">${esc(name(d.dept))}</button><span class="ux-role is-${esc(d.role)}">${esc(ROLE[d.role])}</span></p>${evidence(d)}</div>`).join('') : none('원문이 이름으로 부른 부처가 없습니다.')}
    ${money(order.budget)}</section>
    <section class="ux-panel"><h3>이 명령을 인용한 연방관보 규제</h3>${order.rules.length ? `<ul class="ux-list">${order.rules.map(r => `<li><p class="ux-meta"><time>${esc(r.published)}</time><span class="ux-badge">${esc(ruleKind(r.kind))}</span>${r.depts.map(id => `<button type="button" class="ux-chip" data-ux-dept="${esc(id)}">${esc(name(id))}</button>`).join('')}</p><a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${esc(r.title)} ↗</a></li>`).join('')}</ul>` : none('제목이나 초록에서 이 명령을 인용한 문서가 없습니다.')}</section></div>`;
}

/* -------------------------------------------------------------- mount */

function wire(root, navigate, state, paint) {
  const onClick = event => {
    const hit = event.target.closest('button');
    if (!hit || !root.contains(hit)) return;
    const d = hit.dataset;
    if (d.uxDept) { if (d.uxTopic) topicChoice.set(d.uxDept, d.uxTopic); navigate('department', d.uxDept); return; }
    if (d.uxOpen) { navigate(d.uxOpen, d.uxId); return; }
    if (d.uxTab) Object.assign(state, {tab: d.uxTab, filter: '', shown: PAGE});
    else if (d.uxType !== undefined) Object.assign(state, {type: d.uxType, filter: d.uxType, shown: PAGE});
    else if (d.uxSide) state.side = d.uxSide;
    else if ('uxMore' in d) state.shown += PAGE;
    else return;
    const again = ['uxTab', 'uxType', 'uxSide'].find(k => d[k] !== undefined);
    paint();
    if (again) root.querySelector(`[data-${again.replace(/[A-Z]/g, c => `-${c.toLowerCase()}`)}="${d[again]}"]`)?.focus();
  };
  root.addEventListener('click', onClick);
  return () => root.removeEventListener('click', onClick);
}
export function mountBoard(root, navigate) {
  if (!root) return undefined;
  const state = {}, paint = () => { root.innerHTML = boardMarkup(state); };
  paint();
  return wire(root, navigate, state, paint);
}
const tabMemory = new Map(); // 상세에서 돌아왔을 때 보던 탭을 유지한다.
export function mountDepartment(root, data, navigate) {
  if (!root || !data) return undefined;
  const state = tabMemory.get(data.id) || {tab: 'reports', filter: '', shown: PAGE};
  const topic = topicChoice.get(data.id);
  if (topic) { Object.assign(state, {tab: 'reports', filter: `topic:${topic}`, shown: PAGE}); topicChoice.delete(data.id); }
  tabMemory.set(data.id, state);
  const paint = () => { root.innerHTML = departmentMarkup(data, state); };
  paint();
  return wire(root, navigate, state, paint);
}
export function mountOrder(root, number, navigate) {
  if (!root) return undefined;
  let active = true;
  ordersPromise ||= json('orders').catch(err => { ordersPromise = null; throw err; });
  Promise.all([ordersPromise, prepare()]).then(([data]) => { if (active) root.innerHTML = orderMarkup(data.orders[String(number)]); })
    .catch(() => { if (active) root.innerHTML = none('부처별 영향 자료를 불러오지 못했습니다.'); });
  const off = wire(root, navigate, {}, () => {});
  return () => { active = false; off(); };
}
export const useData = data => { indexData = data; }; // tests
