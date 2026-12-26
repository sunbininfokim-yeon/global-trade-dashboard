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
const tabChoice = new Map(); // 첫 화면의 발언에서 부처의 해당 탭으로 바로 간다.
const topicChoice = new Map(); // 첫 화면에서 고른 주제를 부처 화면으로 넘긴다.

let voicesData = null, xNewsData = null;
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
    el.rel = 'stylesheet'; el.href = new URL('./style.css?v=5', import.meta.url).href;
    el.onload = resolve;
    el.onerror = () => { el.remove(); stylePromise = null; reject(new Error('행정부 화면 스타일을 불러오지 못했습니다.')); };
    document.head.appendChild(el);
  });
}
export async function prepare() {
  const [data, voices, reports] = await Promise.all([indexData || json('index'), voicesData || json('voices_index').catch(() => null), xNewsData || json('x_news').catch(() => null), loadStyle()]);
  indexData = data; voicesData = voices; xNewsData = reports;
}
export const departmentFor = key => indexData?.departments.find(d => d.id === key || d.agency_ids.includes(key))
  || (indexData?.focus || []).find(d => d.id === key) || null;
export const titleFor = key => departmentFor(key)?.name_ko || '부처';
export async function loadDepartment(key) {
  await prepare();
  const dept = departmentFor(key);
  if (!dept) return null;
  if (!deptCache.has(dept.id)) deptCache.set(dept.id, Promise.all([json(dept.id), dept.agency_ids ? json(`voices_${dept.id}`).catch(() => null) : null]).then(([data, voices]) => ({...data, voices, xnews: dept.agency_ids && xNewsData ? {...xNewsData, stories: xNewsData.stories.filter(s => s.dept === dept.id)} : null})).catch(err => { deptCache.delete(dept.id); throw err; }));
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

/* ---------------------------------------------- X posts and interviews */

const RANK = {president:'대통령', secretary:'장관급', deputy:'부장관급', bureau:'차관·국장급'};
const TALK = {interview:'인터뷰', press:'기자회견', testimony:'의회 증언'};
const xUrl = handle => `https://x.com/${encodeURIComponent(handle)}`;
const truthUrl = handle => `https://truthsocial.com/@${encodeURIComponent(handle)}`;
const account = r => r.platform === 'truth' ? ext(truthUrl(r.handle), `트루스소셜 @${r.handle}`) : ext(xUrl(r.handle), `@${r.handle}`);
const clip = (text, size) => { const all = [...String(text || '')]; return all.length > size ? `${all.slice(0, size).join('').trimEnd()}…` : all.join(''); };
const kst = value => new Date(value).toLocaleString('sv-SE', {timeZone:'Asia/Seoul'}).slice(0, 16);
const who = r => `<button type="button" class="ux-chip" data-ux-dept="${esc(r.dept)}" data-ux-open-tab="${r.text ? 'posts' : 'interviews'}">${esc(name(r.dept))}</button><b>${esc(r.name)}</b><span>${esc(r.office)}</span>`;

const otherOutlets = s => s.outlets > s.articles.length ? `<span>외 ${s.outlets - s.articles.length}곳 보도</span>` : '';
function xNewsPanel(data) {
  if (!data?.stories.length) return '';
  return `<section class="ux-panel"><h3>트위터(X) 글을 다룬 보도</h3><ul class="ux-list">${data.stories.slice(0, 8).map(s => { const a = s.articles[0]; return `<li><p class="ux-meta"><time>${esc(s.date.slice(5))}</time><button type="button" class="ux-chip" data-ux-dept="${esc(s.dept)}" data-ux-open-tab="xnews">${esc(name(s.dept))}</button><b>${esc(s.name)}</b><span>${esc(s.office)}</span><span lang="en">${esc(a.outlet)}</span>${otherOutlets(s)}</p>
    <a class="ux-row-link" href="${esc(safeUrl(a.url))}" target="_blank" rel="noopener noreferrer" title="${esc(a.title)}">${esc(a.ko || a.title)} ↗</a></li>`; }).join('')}</ul></section>`;
}
const storyCard = s => `<article class="ux-card"><p class="ux-meta"><time>${esc(s.date)}</time><b>${esc(s.name)}</b><span>${esc(s.office)}</span>${otherOutlets(s)}</p>
  ${s.articles.map(a => `<strong class="ux-title">${esc(a.ko || a.title)}</strong>${a.ko ? `<span class="ux-original" lang="en">${esc(a.title)}</span>` : ''}<p class="ux-links">${ext(a.url, a.outlet)}</p>`).join('')}
  ${s.post ? `<details class="ux-source"><summary>X에 쓴 글 (@${esc(s.post.handle)}, ${esc(kst(s.post.at))})</summary><p class="ux-post">${esc(s.post.ko || s.post.text)}</p>${s.post.ko ? `<p class="ux-post ux-muted" lang="en">${esc(s.post.text)}</p>` : ''}<p class="ux-links">${ext(s.post.url, 'X에서 보기')}</p></details>` : ''}</article>`;
function xNewsMarkup(data, filter, shown) {
  const all = data.xnews.stories, rows = filter ? all.filter(s => s.person === filter) : all;
  const people = [...new Map(all.map(s => [s.person, s.name]))];
  const button = (key, label, count) => `<button type="button" data-ux-type="${esc(key)}" aria-pressed="${key === filter}">${esc(label)} <span>${count}</span></button>`;
  return `${people.length > 1 ? `<div class="ux-filters" role="group" aria-label="사람">${button('', '전체', all.length)}${people.map(([id, label]) => button(id, label, all.filter(s => s.person === id).length)).join('')}</div>` : ''}
    <div class="ux-cards">${rows.slice(0, shown).map(storyCard).join('') || none(`최근 ${data.xnews.days}일 동안 이 부처 직위자의 X 글을 다룬 보도를 찾지 못했습니다.`)}</div>
    ${rows.length > shown ? `<button type="button" class="ux-more" data-ux-more>더 보기 (${rows.length - shown})</button>` : ''}
    <p class="ux-muted ux-note">본인이 X에 쓴 글을 다룬 보도입니다. 같은 글이나 같은 주제의 기사는 하나로 묶어 대표 기사 1건, 크게 보도되고 관점이 다르면 2건까지만 싣습니다. 수집 ${esc(stamp(data.xnews.generated_at))} KST</p>`;
}

function voicesPanels(voices, reports) {
  if (!voices) return '';
  const line = (r, day, title, original) => `<li><p class="ux-meta"><time>${esc(day)}</time>${who(r)}${r.kind ? `<span class="ux-badge">${esc(TALK[r.kind])}</span><span lang="en">${esc(r.outlet)}</span>` : ''}</p>
    <a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer" title="${esc(original)}">${esc(title)} ↗</a></li>`;
  return `<h3 class="ux-section">대통령·장관·부장관·국장급 발언</h3><div class="ux-cols">
    <section class="ux-panel"><h3>X·트루스소셜 게시물</h3><ul class="ux-list">${voices.posts.slice(0, 8).map(r => line(r, kst(r.at).slice(5), clip(r.ko || r.text, 140), r.text)).join('') || `<li>${none('수집된 게시물이 없습니다.')}</li>`}</ul></section>
    <section class="ux-panel"><h3>언론 인터뷰·기자회견</h3><ul class="ux-list">${voices.interviews.slice(0, 8).map(r => line(r, r.date.slice(5), r.ko || r.title, r.title)).join('') || `<li>${none('수집된 인터뷰가 없습니다.')}</li>`}</ul></section>${xNewsPanel(reports)}</div>`;
}

function rosterMarkup(voices, tab, active) {
  return Object.entries(RANK).map(([rank, label]) => {
    const people = voices.people.filter(p => p.rank === rank);
    if (!people.length) return '';
    return `<h4>${label}</h4><div class="ux-people">${people.map(p => `<div class="ux-person"><p><strong>${esc(p.name)}</strong> <span class="ux-muted">${esc(p.office)}</span></p>
      <p class="ux-links">${p.truth ? ext(truthUrl(p.truth), `트루스소셜 @${p.truth}`) : p.x ? ext(xUrl(p.x), `@${p.x}`) : p.agency_x ? `<span class="ux-muted">본인 계정 미확인</span>${ext(xUrl(p.agency_x), `기관 @${p.agency_x}`)}` : ''}</p>
      <p class="ux-meta">${p[tab] ? `<button type="button" class="ux-chip" data-ux-type="${esc(p.id)}" aria-pressed="${active === p.id}">${tab === 'posts' ? '게시물' : '인터뷰'} ${p[tab]}</button>` : ''}${p.basis ? ext(p.basis.url, p.basis.label) : `<span class="ux-money">${p.left ? `${esc(p.left)} 퇴임` : '재직 재확인 필요'}</span>`}${p.note ? `<span>${esc(p.note)}</span>` : ''}</p></div>`).join('')}</div>`;
  }).join('');
}
const postCard = (r, person) => `<article class="ux-card"><p class="ux-meta"><time>${esc(kst(r.at))}</time><b>${esc(person?.name || r.author)}</b><span>${esc(person?.office || '')}</span>${account(r)}</p>
  <p class="ux-body ux-post">${esc(r.ko || r.text)}</p>${r.ko ? `<details class="ux-source"><summary>AI 번역 · 영어 원문 보기</summary><p class="ux-post" lang="en">${esc(r.text)}</p></details>` : ''}<p class="ux-links">${ext(r.url, r.platform === 'truth' ? '트루스소셜에서 보기' : 'X에서 보기')}</p></article>`;
const talkCard = (r, person) => `<article class="ux-card"><p class="ux-meta"><time>${esc(r.date)}</time><span class="ux-badge">${esc(TALK[r.kind])}</span><b>${esc(person?.name || '')}</b><span>${esc(person?.office || '')}</span><span lang="en">${esc(r.outlet)}</span></p>
  <strong class="ux-title">${esc(r.ko || r.title)}</strong>${r.ko ? `<span class="ux-original" lang="en">${esc(r.title)}</span>` : ''}<p class="ux-links">${ext(r.url, r.direct ? '기사·녹취록' : '구글 뉴스 경유')}</p></article>`;

function voicesMarkup(data, tab, filter, shown) {
  const voices = data.voices;
  if (!voices) return none('발언 자료를 불러오지 못했습니다.');
  const people = new Map(voices.people.map(p => [p.id, p])), all = voices[tab], rows = filter ? all.filter(r => r.person === filter) : all;
  const button = (key, label, count) => `<button type="button" data-ux-type="${esc(key)}" aria-pressed="${key === filter}">${esc(label)} <span>${count}</span></button>`;
  const total = voices.counts[tab];
  const grok = voicesData?.status?.posts_from === 'grok';
  return `<details class="ux-feeds ux-roster" ${tab === 'posts' ? 'open' : ''}><summary>직위자 ${voices.people.length}명과 X 계정</summary>${rosterMarkup(voices, tab, filter)}</details>
    <div class="ux-filters" role="group" aria-label="사람">${button('', '전체', all.length)}${voices.people.map(p => [p, all.filter(r => r.person === p.id).length]).filter(([, n]) => n).map(([p, n]) => button(p.id, p.name, n)).join('')}</div>
    ${total > all.length ? `<p class="ux-muted">전체 ${total}건 중 최근 ${all.length}건</p>` : ''}
    <div class="ux-cards">${rows.slice(0, shown).map(r => (tab === 'posts' ? postCard : talkCard)(r, people.get(r.person))).join('') || none(tab === 'posts' ? '수집된 게시물이 없습니다. 위 계정에서 직접 확인하세요.' : '수집된 인터뷰가 없습니다.')}</div>
    ${rows.length > shown ? `<button type="button" class="ux-more" data-ux-more>더 보기 (${rows.length - shown})</button>` : ''}
    <p class="ux-muted">${tab === 'posts' ? `${grok ? '그록(xAI)으로 찾은' : '구글 뉴스 색인에 오른'} 게시물 가운데 X 공식 서비스에서 원문을 확인한 것만 싣습니다. 모든 게시물을 담지는 않습니다.${people.get('donald-trump') ? ' 트럼프 대통령의 트루스소셜 글은 공개 아카이브(trumpstruth.org)에서 최근 45일치를 가져옵니다.' : ''}` : '2026년 1월부터 제목에 인터뷰나 기자회견임이 드러난 보도와 녹취록만 모읍니다. 의회 증언은 ‘의회 보고·증언’ 탭에 있습니다.'} 수집 ${esc(stamp(voices.generated_at))} KST</p>`;
}

/* ------------------------------------------------------------ landing */

export function boardMarkup({type = '', side = 'house'} = {}, data = indexData, voices = voicesData, reports = xNewsData) {
  const rows = data.latest_reports.filter(r => !type || (type === 'flagship' ? r.flagship : r.type === type));
  const decisions = side === 'congress' ? data.laws : data.decisions;
  const tile = d => `<button type="button" class="ux-dept" data-ux-dept="${esc(d.id)}">
      <strong>${esc(d.name_ko)}</strong><small lang="en">${esc(d.name_en)}</small>
      <dl><div><dt>보고서</dt><dd>${d.counts.reports}</dd></div><div><dt>의회 보고</dt><dd>${d.counts.congress ?? 0}</dd></div><div><dt>백악관 지시</dt><dd>${d.counts.directives}</dd></div><div><dt>규제</dt><dd>${d.counts.rules}</dd></div><div><dt>법안·법률</dt><dd>${d.counts.legislation}</dd></div></dl></button>`;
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
    ${voicesPanels(voices, reports)}<h3 class="ux-section">보고서와 결정</h3>
    <div class="ux-cols">
      <section class="ux-panel"><h3>최근 보고서</h3>
        <div class="ux-filters" role="group" aria-label="보고서 분류">${typeFilters(data.latest_reports, type)}</div>
        <ul class="ux-list">${rows.slice(0, PAGE).map(r => `<li><p class="ux-meta"><time>${esc(r.date)}</time><button type="button" class="ux-chip" data-ux-dept="${esc(r.dept)}">${esc(name(r.dept))}</button><span>${esc(r.series || data.report_types[r.type])}</span></p>
          <a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${esc(r.title_ko || r.title)} ↗</a></li>`).join('') || `<li>${none('이 분류의 보고서가 없습니다.')}</li>`}</ul></section>
      <section class="ux-panel"><h3>최근 의회 보고</h3><ul class="ux-list">${(data.latest_congress || []).slice(0, PAGE).map(r => `<li><p class="ux-meta"><time>${esc(r.date)}</time><button type="button" class="ux-chip" data-ux-dept="${esc(r.dept)}" data-ux-open-tab="congress">${esc(name(r.dept))}</button><span>${esc(r.series || ORIGIN[r.origin] || data.report_types[r.type])}</span></p>
          <a class="ux-row-link" href="${esc(safeUrl(r.url))}" target="_blank" rel="noopener noreferrer">${esc(r.title_ko || r.title)} ↗</a></li>`).join('') || `<li>${none('수집된 의회 보고가 없습니다.')}</li>`}</ul></section>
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

const TABS = [['reports','보고서'], ['congress','의회 보고·증언'], ['directives','백악관 지시'], ['rules','연방관보 규제'], ['legislation','의회 법안·법률'], ['budget','예산'],
  ['posts','X 계정·게시물'], ['xnews','트위터(X) 보도'], ['interviews','언론 인터뷰']];
const SPOKEN = new Set(['posts', 'interviews']);
// 법에 따라 의회에 낸 보고서와 직위자의 의회 증언
const congressRows = data => [...(data.congress || []), ...(data.voices?.testimony || [])].sort((a, b) => (b.date || '').localeCompare(a.date || ''));
const TAB_FILTERS = {
  congress: [['', '전체'], ['report', '제출 보고서'], ['testimony', '의회 증언']],
  directives: [['', '전체'], ['directed', '지시 대상'], ['money', '예산 문구']],
  rules: [['', '전체'], ['order', '행정명령 후속'], ['final', '최종규칙'], ['proposed', '규칙안']],
  legislation: [['', '전체'], ['law', '법률'], ['open', '심사 중'], ['money', '예산 문구']],
};
export function filterRows(tab, rows, key) {
  if (!key) return rows;
  if (key.startsWith('topic:')) return rows.filter(r => `topic:${r.topic}` === key);
  const test = {
    reports: r => key === 'flagship' ? r.flagship : r.type === key,
    congress: r => (key === 'testimony') === Boolean(r.person),
    directives: r => key === 'money' ? r.budget.length : r.role === key,
    rules: r => key === 'order' ? r.orders.length : key === 'final' ? r.kind === 'rule' : r.kind === 'proposed',
    legislation: r => key === 'money' ? r.budget.length : key === 'law' ? r.stage === 'enacted' : r.stage !== 'enacted',
  }[tab];
  return rows.filter(test);
}
export function departmentMarkup(data, {tab = 'reports', filter = '', shown = PAGE} = {}) {
  const focus = data.kind === 'focus', tabs = TABS.filter(([k]) => k === 'xnews' ? data.xnews : focus ? k !== 'budget' && !SPOKEN.has(k) : data.voices || !SPOKEN.has(k));
  const cards = {reports: reportCard, congress: r => r.person ? talkCard(r, data.voices.people.find(p => p.id === r.person)) : reportCard(r, data.topics ? {...data, topics:null} : data), directives: directiveCard, rules: ruleCard, legislation: billCard};
  let body;
  if (tab === 'budget') body = budgetMarkup(data.budget);
  else if (tab === 'xnews') body = xNewsMarkup(data, filter, shown);
  else if (SPOKEN.has(tab)) body = voicesMarkup(data, tab, filter, shown);
  else {
    const all = tab === 'congress' ? congressRows(data) : data[tab], rows = filterRows(tab, all, filter);
    const filters = tab === 'reports' ? (data.topics ? topicFilters(data, filter) : typeFilters(all, filter))
      : TAB_FILTERS[tab].filter(([k]) => !(focus && k === 'directed')).map(([k, l]) => `<button type="button" data-ux-type="${k}" aria-pressed="${k === filter}">${l} <span>${filterRows(tab, all, k).length}</span></button>`).join('');
    const total = tab === 'congress' ? all.length : data.counts[tab];
    body = `<div class="ux-filters" role="group" aria-label="분류">${filters}</div>
      ${total > all.length ? `<p class="ux-muted">전체 ${total}건 중 최근 ${all.length}건</p>` : ''}
      <div class="ux-cards">${rows.slice(0, shown).map(r => cards[tab](r, data)).join('') || none('이 조건에 맞는 항목이 없습니다.')}</div>
      ${rows.length > shown ? `<button type="button" class="ux-more" data-ux-more>더 보기 (${rows.length - shown})</button>` : ''}${tab === 'reports' ? sourcesMarkup(data.sources) : tab === 'congress' ? '<p class="ux-muted">법률에 따라 의회에 낸 보고서(감찰관 반기보고 포함)와, 제목에 의회 증언임이 드러난 보도·영상을 모읍니다.</p>' : ''}`;
  }
  return `<div class="ux"><header class="ux-head"><h2>${esc(data.name_ko)} <span lang="en">${esc(data.name_en)}</span></h2><small>수집 ${esc(stamp(data.generated_at))} KST</small></header>
    <div class="ux-tabs" role="tablist">${tabs.map(([k, l]) => `<button type="button" role="tab" data-ux-tab="${k}" aria-selected="${k === tab}">${k === 'posts' && data.voices.people.some(p => p.truth) ? 'X·트루스소셜' : l}${k === 'budget' ? '' : ` <span>${k === 'xnews' ? data.xnews.stories.length : SPOKEN.has(k) ? data.voices.counts[k] : k === 'congress' ? congressRows(data).length : data.counts[k]}</span>`}</button>`).join('')}</div>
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
    if (d.uxDept) { if (d.uxTopic) topicChoice.set(d.uxDept, d.uxTopic); if (d.uxOpenTab) tabChoice.set(d.uxDept, d.uxOpenTab); navigate('department', d.uxDept); return; }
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
  const wanted = tabChoice.get(data.id);
  if (wanted) { Object.assign(state, {tab: wanted, filter: '', shown: PAGE}); tabChoice.delete(data.id); }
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
export const useData = (data, voices = null) => { indexData = data; voicesData = voices; }; // tests
