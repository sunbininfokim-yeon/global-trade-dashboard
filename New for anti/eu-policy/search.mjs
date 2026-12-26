const $ = id => document.getElementById(id);
const names = { R: '규정', L: '지침', D: '결정' };
const kindOf = id => (id[0] === '5' ? '법안 (집행위 제안)' : names[id[5]]);

export function startSearch() {
  const form = $('search-form'), q = $('search-q'), kind = $('search-kind'), years = $('search-years'), force = $('search-force');
  const panel = $('search-panel'), status = $('search-status'), list = $('search-results'), more = $('search-more');
  let revision = 0, page = 0, active;

  function rows(entries) {
    for (const row of entries) {
      const li = document.createElement('li');
      const meta = document.createElement('small');
      meta.textContent = [row.date, kindOf(row.id), row.id,
        row.force === true ? '시행 중' : row.force === false ? '시행 전 또는 효력 종료' : ''].filter(Boolean).join(' · ');
      const a = document.createElement('a');
      a.href = 'https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:' + encodeURIComponent(row.id);
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = row.title + ' ↗';
      li.append(meta, a);
      list.append(li);
    }
  }

  async function load(next) {
    const current = ++revision;
    if (next === 0) list.replaceChildren();
    panel.hidden = false;
    more.hidden = true;
    status.textContent = 'EU 출판국에서 조회 중…';
    try {
      const params = new URLSearchParams({ feed: 'search', ...active, page: next });
      const response = await fetch('/api/europe/law-versions?' + params, { signal: AbortSignal.timeout(30000) });
      if (!response.ok) throw Error('Unavailable');
      const data = await response.json();
      if (current !== revision) return;
      page = next;
      rows(data.entries);
      more.hidden = !data.more || page >= 20;
      const count = list.childElementCount;
      if (data.unknown.length) status.textContent = '‘' + data.unknown.join(', ') + '’에 맞는 영문 검색어를 찾지 못했습니다. 영어 단어나 법령 번호로 검색하세요.';
      else if (!data.used.length) status.textContent = '검색어를 두 글자 이상 입력하세요.';
      else status.textContent = (/^\d{5}/.test(data.used[0]) ? '법령 번호 검색' : '영문 검색어: ' + data.used.join(' + ')) + ' · '
        + (count ? (data.more ? '최신순 ' + count + '건 표시' : '총 ' + count + '건') : '결과 없음');
    } catch {
      if (current !== revision) return;
      more.hidden = next === 0;
      status.textContent = '검색에 실패했습니다. 잠시 후 다시 시도하세요.';
    }
  }

  function submit() {
    active = { q: q.value.trim(), kind: kind.value, years: years.value, force: force.checked ? '1' : '' };
    const url = new URL(location.href);
    for (const key of ['q', 'kind', 'years', 'force']) {
      if (active.q && active[key] && active[key] !== 'all') url.searchParams.set(key, active[key]);
      else url.searchParams.delete(key);
    }
    history.replaceState(history.state, '', url);
    if (active.q) load(0);
    else close();
  }
  function close() {
    revision++;
    panel.hidden = true;
    list.replaceChildren();
  }
  function sync() {
    force.disabled = kind.value === 'PC';
    if (force.disabled) force.checked = false;
  }

  form.addEventListener('submit', event => { event.preventDefault(); submit(); });
  for (const control of [kind, years, force]) control.addEventListener('change', () => { sync(); if (q.value.trim()) submit(); });
  more.addEventListener('click', () => load(page + 1));
  $('search-close').addEventListener('click', () => { q.value = ''; submit(); q.focus(); });

  const saved = new URLSearchParams(location.search);
  if (saved.get('q')) {
    q.value = saved.get('q').slice(0, 100);
    for (const [control, key] of [[kind, 'kind'], [years, 'years']]) {
      if ([...control.options].some(option => option.value === saved.get(key))) control.value = saved.get(key);
    }
    force.checked = saved.get('force') === '1';
    sync();
    submit();
  }
}
