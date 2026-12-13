const types = {bill:'법안', public_law:'공법', executive_order:'행정명령', regulation:'규제'};
const groups = {
  support:'지지', oppose:'반대', amend:'수정 요청', delay:'시행 연기 요청',
  strengthen:'강화 요청', unconfirmed:'입장 미확인',
};
const escape = value => String(value ?? '').replace(/[&<>"']/g, char =>
  ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char]);
const identity = /^[a-zA-Z0-9:_-]{1,200}$/;
const pageSize = 25;

export function compareLeaf(type, id) {
  return 'compare:' + new URLSearchParams({policy_type:type,policy_id:id});
}

function sourceLink(value) {
  try {
    const url = new URL(value);
    if (url.protocol === 'https:' && ['efile.fara.gov','lda.gov','lda.senate.gov'].includes(url.hostname) && !url.username && !url.password) {
      return `<a href="${escape(url.href)}" target="_blank" rel="noopener noreferrer">공식 원문 ↗</a>`;
    }
  } catch { /* Not every record has a usable original URL. */ }
  return '';
}

const branches = {legislative:'의회',executive:'행정부',judicial:'사법부',state_local:'주·지방정부',media:'언론'};

function partyMarkup(row) {
  const recipients = (row.recipients || []).map(person =>
    [...new Set([person.name,person.role,person.department,person.organization,branches[person.branch]].filter(Boolean))].join(' · '));
  const subject = [row.issue_code,row.issue].filter(Boolean).join(' · ');
  return `<dl class="lobby-position-fields">
    <dt>개별 로비스트</dt><dd>${escape((row.lobbyists || []).join(', ') || '미확인')}</dd>
    <dt>${row.party_scope === 'lda_issue_block' ? '신고된 접촉 기관' : '접촉 대상'}</dt>
    <dd>${recipients.length ? `<ul>${recipients.map(person=>`<li>${escape(person)}</li>`).join('')}</ul>` : '미확인'}</dd>
    <dt>쟁점</dt><dd>${escape(subject || '미확인')}</dd>
    <dt>관련 정책</dt><dd>${escape(row.raw_reference || '미확인')}</dd>
  </dl>
  ${row.party_scope === 'lda_issue_block' ? '<p class="lobby-note">같은 신고 이슈에 기재된 로비스트와 기관입니다. 개별 면담 상대는 확인되지 않습니다.</p>' : ''}`;
}

function evidenceMarkup(row, policyType, policyId) {
  const location = row.location?.page ? 'PDF ' + row.location.page + '쪽'
    : row.location?.json_path ? '신고 이슈 묶음' : '신고서';
  return `<article>
    <strong>${escape(row.client_name || '의뢰인 미확인')}</strong>
    <p class="lobby-card-meta">${escape((row.source || '').toUpperCase())} · ${escape(row.source_date || '신고일 미확인')}${row.registrant_name ? ' · 대리 ' + escape(row.registrant_name) : ''}</p>
    ${partyMarkup(row)}
    ${policyType === 'bill' || policyType === 'executive_order' ? `<button type="button" data-compare-policy="${escape(policyId)}" data-compare-view="${policyType === 'bill' ? 'bill' : 'eo'}">관련 ${types[policyType]} 보기</button>` : ''}
    ${row.statement ? `<blockquote class="lobby-text">${escape(row.statement)}</blockquote>` : ''}
    ${row.excerpt ? `<details><summary>원문 문맥 · ${escape(location)}</summary><blockquote class="lobby-text">${escape(row.excerpt)}</blockquote></details>`
      : `<p class="lobby-note">확인된 정책 표기 ${escape(row.raw_reference)} · 연결 지점의 본문 미확보</p>`}
    ${sourceLink(row.source_url)}
    ${row.record_id ? `<button type="button" data-compare-record="${escape(row.record_id)}">신고서 보기</button>` : ''}
  </article>`;
}

export function mountComparison(root, navigate, initial = new URLSearchParams()) {
  const type = initial.get('policy_type');
  const id = initial.get('policy_id');
  const selected = Object.hasOwn(types,type) && identity.test(id ?? '');
  let active = true;
  let controller;
  let offset = 0;
  root.innerHTML = `<button type="button" data-compare-back>← 로비 탐색</button>
    <h2>입장 비교${selected ? ' · ' + escape(types[type]) + ' ' + escape(id) : ''}</h2>
    <form data-compare-form>
      <select name="policy_type" aria-label="정책 종류">${Object.entries(types).map(([key,label]) =>
        `<option value="${key}">${label}</option>`).join('')}</select>
      <input type="text" name="policy_id" aria-label="정책 ID" placeholder="예: 119-hr-4687" maxlength="200" required>
      <button>비교</button>
    </form>
    <p class="lobby-note">같은 정책 ID가 확인된 공시를 비교합니다. 자동 분류의 근거를 각 공시 원문에서 확인할 수 있습니다.</p>
    ${selected ? `<label>공시 제도 <select data-compare-source><option value="">FARA + LDA</option><option value="fara">FARA</option><option value="lda">LDA</option></select></label>` : ''}
    <div data-compare-results role="status"></div>
    ${selected ? `<div class="lobby-pages" data-compare-pages hidden>
      <button type="button" data-compare-page="prev">이전</button><span data-compare-index></span>
      <button type="button" data-compare-page="next">다음</button>
    </div>` : ''}`;
  const form = root.querySelector('[data-compare-form]');
  if (selected) {
    form.elements.policy_type.value = type;
    form.elements.policy_id.value = id;
  }
  const source = root.querySelector('[data-compare-source]');
  const results = root.querySelector('[data-compare-results]');
  const load = async () => {
    controller?.abort();
    const request = new AbortController();
    controller = request;
    const params = new URLSearchParams({policy_type:type,policy_id:id,offset:String(offset),limit:String(pageSize)});
    if (source.value) params.set('source',source.value);
    const pages = root.querySelector('[data-compare-pages]');
    pages.hidden = true;
    results.textContent = '연결된 공시를 불러오는 중입니다.';
    try {
      const response = await fetch('/api/us/lobbying/positions?' + params, {signal:request.signal});
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '조회 실패');
      if (!active || request.signal.aborted) return;
      const panels = Object.entries(groups).flatMap(([key,label]) => {
        const rows = data.items.filter(row => row.position === key);
        return rows.length ? [`<section class="lobby-position-group" data-position="${key}">
          <h3>${label} <small>${rows.length}건</small></h3>
          ${rows.map(row=>evidenceMarkup(row,type,id)).join('')}</section>`] : [];
      });
      results.innerHTML = panels.length
        ? '<div class="lobby-position-grid">' + panels.join('') + '</div>'
        : '<p>이 조건에서 정책 ID가 확인된 공시가 없습니다.</p>';
      pages.hidden = !(offset || data.has_more);
      root.querySelector('[data-compare-index]').textContent = Math.floor(offset / pageSize) + 1;
      root.querySelector('[data-compare-page="prev"]').disabled = !offset;
      root.querySelector('[data-compare-page="next"]').disabled = !data.has_more;
    } catch (error) {
      if (active && !request.signal.aborted) results.textContent = error.message;
    }
  };
  const submit = event => {
    event.preventDefault();
    const value = form.elements.policy_id.value.trim().toLowerCase();
    if (!identity.test(value)) {
      results.textContent = '공식 정책 ID를 입력해 주세요. 예를 들어 하원 법안은 119-hr-4687 형식입니다.';
      return;
    }
    if (selected && value === id && form.elements.policy_type.value === type) {
      offset = 0;
      void load();
      return;
    }
    navigate('lobbying',compareLeaf(form.elements.policy_type.value,value));
  };
  const click = event => {
    const button = event.target.closest('button');
    if (!button) return;
    if (button.hasAttribute('data-compare-back')) navigate('lobbying');
    if (button.dataset.comparePolicy) navigate(button.dataset.compareView,button.dataset.comparePolicy);
    if (button.dataset.compareRecord) navigate('lobbying',button.dataset.compareRecord);
    if (button.dataset.comparePage) {
      offset = Math.max(0,offset + (button.dataset.comparePage === 'next' ? pageSize : -pageSize));
      void load();
    }
  };
  const changeSource = () => { offset = 0; void load(); };
  form.addEventListener('submit',submit);
  root.addEventListener('click',click);
  source?.addEventListener('change',changeSource);
  if (selected) void load();
  return () => {
    active = false;
    controller?.abort();
    form.removeEventListener('submit',submit);
    root.removeEventListener('click',click);
    source?.removeEventListener('change',changeSource);
  };
}
