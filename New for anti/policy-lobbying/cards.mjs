import { compareLeaf } from './compare.mjs';
import { agencyLabel } from './agencies.mjs';
// 주제 × 국가·기업 × 기관 검색 (LDA+FARA activity cards, /api/us/lobbying/cards).
// One card = one LDA issue block or one FARA activity: who (country) -> via
// (registrant) -> where (agencies) -> what -> when, with the official filing.
// US policy search and Indonesia stay separate; bills appear only through
// confirmed explicit references (policy_links).
const esc = value => String(value ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = value => { try { const u = new URL(value); return u.protocol === 'https:' ? u.href : ''; } catch { return ''; } };

import { COUNTRIES, THEMES, keywordPresetLabel } from './browse.mjs';
export { THEMES } from './browse.mjs';
const countryLabel = code => COUNTRIES[code] ? `${COUNTRIES[code]} (${code})` : code;
const options = (labels, all) => `<option value="">${all}</option>` + Object.entries(labels).map(([v, l]) => `<option value="${v}">${esc(l)}</option>`).join('');
const PAGE = 25;

function cardMarkup(c) {
  const parent = (c.foreign_entities || []).find(e => e.via === 'parent');
  const others = (c.foreign_entities || []).filter(e => e.via !== 'parent' && e.name);
  const link = safeUrl(c.source_url);
  const policies = [...new Map((c.policy_links || []).map(l => [l.type + ':' + l.id, l])).values()].map(l => l.type === 'bill'
    ? `<button type="button" data-policy="${esc(l.id)}">${esc(l.reference || l.id)}</button>`
    : `<span>${esc(l.reference || l.id)}</span>`).join(' ');
  return `<article class="lobby-card">
    <p class="lobby-card-who"><strong>${esc(c.actor_name || '의뢰인 미기재')}</strong>
      ${c.actor_country ? `<span class="lobby-chip">${esc(countryLabel(c.actor_country))}</span>` : ''}
      ${parent ? `<small>모회사 ${esc(parent.name)} 기준 국가 (LDA 신고상 국가: ${esc((c.countries || []).filter(x => x !== parent.country).join(', ') || '미기재')})</small>` : ''}
      ${others.length ? `<small>신고된 해외 이해관계자: ${others.map(e => esc(e.name) + (e.country ? ` (${esc(e.country)})` : '')).join(' · ')}</small>` : ''}</p>
    <p class="lobby-card-route">${c.intermediary && c.intermediary !== c.actor_name ? `대리 ${esc(c.intermediary)} → ` : ''}${(c.targets || []).length ? (c.targets || []).map(t => `<button type="button" class="lobby-chip" data-target="${esc(t)}" title="${esc(t)}">${esc(agencyLabel(t))}</button>`).join(' ') : '<span class="lobby-note">접촉 기관 미기재</span>'}</p>
    <p class="lobby-text">${esc(c.abstract)}</p>
    <p class="lobby-card-meta">${esc(c.source.toUpperCase())} · ${esc(c.occurred_on || '날짜 미확인')}${c.issue_code ? ' · ' + esc(c.issue_code) : ''}
      ${(c.themes || []).map(t => ` · ${esc(THEMES[t] || t)}`).join('')}${c.similarity != null ? ` · 유사도 ${Number(c.similarity).toFixed(2)}` : ''}
      ${link ? ` · <a href="${esc(link)}" target="_blank" rel="noopener noreferrer">공식 원문 ↗</a>` : ''}
      ${c.record_id ? ` · <button type="button" data-record="${esc(c.record_id)}">신고서 보기</button>` : ''}</p>
    ${policies ? `<p class="lobby-card-meta">명시된 정책: ${policies}</p>` : ''}
  </article>`;
}

function facetMarkup(title, items, attr, label = v => v) {
  if (!items?.length) return '';
  return `<div class="lobby-facet"><h3>${esc(title)}</h3>${items.slice(0, 12).map(f =>
    `<button type="button" class="lobby-chip" data-${attr}="${esc(f.value)}">${esc(label(f.value))} <small>${Number(f.count).toLocaleString()}</small></button>`).join('')}</div>`;
}

export function mountCards(root, navigate, initialFilters = new URLSearchParams()) {
  let active = true, controller = null, offset = 0;
  root.innerHTML = `<button type="button" data-documents>← 로비 탐색</button><h2 data-cards-title>로비 활동</h2>
    <p class="lobby-note">LDA 이슈 묶음과 FARA 활동을 한 장씩 카드로 묶었습니다(LDA는 2021년 신고분부터). 미국 자회사로 신고한 외국 기업은 모회사 국가로도 잡힙니다.
      금액은 이슈별로 나누지 않으며, 법안은 신고서에 명시된 경우에만 연결합니다.</p>
    <form data-cards-form>
      <input name="q" type="search" placeholder="예: 반도체 수출통제, CHIPS Act 보조금" aria-label="활동 내용 검색" maxlength="300">
      <select name="mode" aria-label="검색 방식"><option value="semantic">의미 검색</option><option value="keyword">단어 검색</option></select>
      <select name="theme" aria-label="주제">${options(THEMES, '모든 주제')}</select>
      <select name="country" aria-label="국가">${options(COUNTRIES, '모든 국가')}</select>
      <select name="source" aria-label="공시 제도"><option value="">LDA + FARA</option><option value="lda">LDA</option><option value="fara">FARA</option></select>
      <select name="year_from" aria-label="시작 연도"><option value="">전체 연도</option>${[2026, 2025, 2024, 2023, 2022, 2021].map(y => `<option value="${y}">${y}년부터</option>`).join('')}</select>
      <input type="hidden" name="target"><button>조회</button>
    </form>
    <div data-cards-active></div><div data-compare-options></div><details class="lobby-facets-box" data-facets-box><summary>결과 나눠 보기 · 국가 · 접촉 기관 · 기업 · 주제</summary><div data-cards-facets class="lobby-facets"></div></details>
    <div data-cards-results role="status"></div>
    <div class="lobby-pages"><button type="button" data-cards-page="prev" disabled>이전</button><span data-cards-page-label></span><button type="button" data-cards-page="next" disabled>다음</button></div>`;
  const form = root.querySelector('[data-cards-form]');
  root.querySelector('[data-facets-box]').open = !matchMedia('(max-width: 600px)').matches;
  const country = initialFilters.get('country');
  const theme = initialFilters.get('theme');
  const term = (initialFilters.get('q') || '').slice(0, 300);
  if (Object.hasOwn(COUNTRIES, country)) form.elements.country.value = country;
  if (Object.hasOwn(THEMES, theme)) form.elements.theme.value = theme;
  if (initialFilters.get('mode') === 'keyword') form.elements.mode.value = 'keyword';
  form.elements.q.value = term;

  const load = async () => {
    controller?.abort(); controller = new AbortController();
    const query = new URLSearchParams(new FormData(form));
    for (const [k, v] of [...query]) if (!v) query.delete(k);
    if (!query.get('q')) query.delete('mode');
    query.set('offset', String(offset));
    const term = query.get('q');
    const label = query.get('mode') === 'keyword' ? keywordPresetLabel(term) : null;
    const scope = [THEMES[query.get('theme')], COUNTRIES[query.get('country')], label || term].filter(Boolean);
    root.querySelector('[data-cards-title]').textContent = scope.length ? scope.join(' · ') + ' 로비 활동' : '로비 활동';
    const target = form.elements.target.value;
    root.querySelector('[data-cards-active]').innerHTML = target
      ? `<p>접촉 기관: <button type="button" class="lobby-chip" data-clear-target title="${esc(target)}">${esc(agencyLabel(target))} ✕</button></p>` : '';
    const results = root.querySelector('[data-cards-results]');
    const compareOptions = root.querySelector('[data-compare-options]');
    compareOptions.innerHTML = '';
    results.textContent = '조회 중입니다.';
    for (const b of root.querySelectorAll('[data-cards-page]')) b.disabled = true;
    try {
      const res = await fetch('/api/us/lobbying/cards?' + query, {signal: controller.signal});
      const data = await res.json();
      if (!res.ok) throw Error(data.error || '조회 실패');
      if (!active) return;
      root.querySelector('[data-cards-facets]').innerHTML =
        facetMarkup('국가', data.countries, 'country', countryLabel) +
        facetMarkup('접촉 기관', data.targets, 'target', agencyLabel) +
        facetMarkup('기업·의뢰인', data.actors, 'actor') +
        facetMarkup('주제', data.themes, 'theme', t => THEMES[t] || t);
      const policies = new Map();
      for (const item of data.items || []) {
        for (const policy of item.policy_links || []) {
          const leaf = compareLeaf(policy.type,policy.id);
          if (!policies.has(leaf)) policies.set(leaf,policy.reference || policy.id);
        }
      }
      if (policies.size) {
        compareOptions.innerHTML = '<h3>입장 비교</h3><div class="lobby-browse-tools">'
          + [...policies].slice(0,8).map(([leaf,label]) =>
            `<button type="button" data-compare-leaf="${esc(leaf)}">${esc(label)}</button>`).join('') + '</div>';
      }
      const total = Number(data.total || 0);
      results.innerHTML = `<p>활동 카드 ${total.toLocaleString()}장${data.semantic ? ' · 의미 유사도순' : ' · 최신순'}</p>` +
        ((data.items || []).length ? data.items.map(cardMarkup).join('') : '<p>조건에 맞는 활동이 없습니다. 주제·국가 조건을 줄여 보세요.</p>');
      root.querySelector('[data-cards-page="prev"]').disabled = offset === 0;
      root.querySelector('[data-cards-page="next"]').disabled = offset + PAGE >= total;
      root.querySelector('[data-cards-page-label]').textContent = total ? `${Math.floor(offset / PAGE) + 1} / ${Math.ceil(total / PAGE)}` : '';
    } catch (error) {
      if (active && error.name !== 'AbortError') results.textContent = error.message;
    }
  };

  const setAndLoad = (name, value) => { form.elements[name].value = value; offset = 0; void load(); };
  const click = e => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.hasAttribute('data-documents')) navigate('lobbying');
    else if (b.dataset.compareLeaf) navigate('lobbying',b.dataset.compareLeaf);
    else if (b.dataset.record) navigate('lobbying', b.dataset.record);
    else if (b.dataset.policy) navigate('bill', b.dataset.policy);
    else if (b.dataset.target !== undefined) setAndLoad('target', b.dataset.target);
    else if (b.hasAttribute('data-clear-target')) setAndLoad('target', '');
    else if (b.dataset.country) setAndLoad('country', b.dataset.country);
    else if (b.dataset.theme) setAndLoad('theme', b.dataset.theme);
    else if (b.dataset.actor) { form.elements.mode.value = 'keyword'; setAndLoad('q', b.dataset.actor); }
    else if (b.dataset.cardsPage) { offset = Math.max(0, offset + (b.dataset.cardsPage === 'next' ? PAGE : -PAGE)); void load(); }
  };
  const submit = e => { if (e.target === form) { e.preventDefault(); offset = 0; void load(); } };
  root.addEventListener('click', click); root.addEventListener('submit', submit);
  void load();
  return () => { active = false; controller?.abort(); root.removeEventListener('click', click); root.removeEventListener('submit', submit); };
}
