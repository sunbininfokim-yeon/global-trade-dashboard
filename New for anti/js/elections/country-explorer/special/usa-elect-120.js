import { escapeHtml } from '../../ui.js';

// 제120대 의회 당선자 (ui_ready.congress.elect_120). Cursor 인계
// HANDOFF_CLAUDE_ELECTIONS_120_ELECT.md 의 규칙을 그대로 따른다:
// - AP 판정은 '확정'·'공식'이 아니다. 배지는 call_status_label_ko 그대로.
// - 다수당 줄에는 projected_majority.basis_ko 를 붙인다. 상원 seats 는 정당 의석만이라
//   무소속(코커스)은 composition_reported.IND 로 따로 보인다.
// - 미확정 의석의 leader 는 '선두'로만 쓴다. 대의원은 reported_winner 를 '보도'로만.
// - certification_overdue 는 '인증 안 됨'이 아니라 '공식 확인 못함'이다.
// 119대 현직 화면과 섞지 않도록 별도 접이 블록으로만 그린다.
export const OPENING_DAY = '2027-01-03';
const PARTY = { DEM: '민주당', GOP: '공화당', IND: '무소속' };
const partyKo = (abbr) => PARTY[abbr] || abbr || '정당 미상';
const STATUS_CLASS = { certified: 'is-certified', ap_call: 'is-call', runoff: 'is-pending', rcv_pending: 'is-pending', uncalled: 'is-pending' };

const safeUrl = (url) => {
    try {
        const parsed = new URL(url);
        return parsed.protocol === 'https:' ? parsed.href : '';
    } catch {
        return '';
    }
};
const link = (label, url) => {
    const href = safeUrl(url);
    return href ? `<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">${escapeHtml(label)} ↗</a>` : escapeHtml(label);
};
const counts = (map) => Object.entries(map || {}).filter(([, n]) => n > 0)
    .map(([abbr, n]) => `${partyKo(abbr)} ${n}석`).join(' · ');
const seatLabel = (row) => row.chamber === 'senate'
    ? `${row.state} 상원${row.special ? ' 보궐' : ''}` : `${row.state}-${row.district}`;
const badge = (row) => `<span class="usa-elect-badge ${STATUS_CLASS[row.call_status] || ''}">${escapeHtml(row.call_status_label_ko || row.call_status)}</span>`;

const unresolvedHtml = (rows, today) => rows.map((row) => {
    const who = row.runoff_candidates?.length
        ? row.runoff_candidates.map((c) => `${escapeHtml(c.name)}(${escapeHtml(partyKo(c.party))})`).join(' 대 ')
        : row.leader ? `선두 ${escapeHtml(row.leader.name)}(${escapeHtml(partyKo(row.leader.party))})` : '판정 없음';
    const due = row.expected_resolution_date;
    const when = due ? ` · ${escapeHtml(due)} ${due < today ? '예정이었음' : '예정'}` : '';
    const late = row.stale || (due && due < today);
    return `<li><strong>${escapeHtml(row.label)}</strong> · ${escapeHtml(row.call_status === 'runoff' ? '결선' : '미확정')} · ${who}${when}${late ? ' · <em>갱신 지연</em>' : ''}</li>`;
}).join('');

const seatRow = (row) => {
    const winner = row.winner_name
        ? `${escapeHtml(row.winner_name)} · ${escapeHtml(partyKo(row.party))}`
        : row.leader ? `선두 ${escapeHtml(row.leader.name)} · ${escapeHtml(partyKo(row.leader.party))}` : '판정 없음';
    const notes = [
        row.flipped ? `<span title="${row.redistricted ? '선거구 경계가 119대와 달라, 같은 번호 지역구 기준 비교입니다' : '119대 같은 의석의 정당 기준'}">${escapeHtml(partyKo(row.prior_party))}→${escapeHtml(partyKo(row.party))}</span>` : '',
        row.redistricted ? '<span title="지역구 경계가 119대와 다릅니다">경계 변경</span>' : '',
        (row.incumbent_defeated || []).length ? `현직 ${row.incumbent_defeated.map((p) => escapeHtml(p.name)).join(', ')} 낙선` : '',
        row.stale ? '<em>갱신 지연</em>' : '',
    ].filter(Boolean).join(' · ');
    const source = row.certification_source_url
        ? link('주 인증', row.certification_source_url) : row.call_source_url ? link('판정 출처', row.call_source_url) : '';
    return `<div><span>${escapeHtml(seatLabel(row))}</span><strong>${winner}</strong>${badge(row)}
        ${notes ? `<small>${notes}</small>` : ''}${source ? `<small>${source}</small>` : ''}</div>`;
};

const delegateRow = (row) => {
    const rep = row.reported_winner;
    return `<div><span>${escapeHtml(row.state)} 대의원</span><strong>${rep
        ? `${escapeHtml(rep.name)} · ${escapeHtml(partyKo(rep.party))}` : '판정 없음'}</strong>
        <span class="usa-elect-badge is-pending">${rep ? '보도' : escapeHtml(row.call_status_label_ko || '미확정')}</span>
        ${rep?.source_url ? `<small>${link('보도 출처', rep.source_url)}</small>` : ''}</div>`;
};

export const usaElect120Html = (elect, chamber, today) => {
    const summary = elect?.summary?.[chamber];
    if (!summary) return '';
    const archival = today >= OPENING_DAY;
    const majority = summary.projected_majority;
    const seats = (elect.seats || []).filter((row) => row.chamber === chamber)
        .sort((a, b) => a.state.localeCompare(b.state) || (Number(a.district) || 0) - (Number(b.district) || 0));
    const statusLine = Object.entries(summary.status_counts || {}).filter(([, n]) => n > 0)
        .map(([key, n]) => `${escapeHtml(summary.status_labels_ko?.[key] || key)} ${n}`).join(' · ');
    const independents = chamber === 'senate' && summary.composition_reported?.IND
        ? ` · 무소속 ${summary.composition_reported.IND}석은 정당 의석과 따로 셉니다` : '';
    const overdue = elect.summary.certification_overdue || [];
    const unverified = Object.keys(elect.summary.certification_reported_unverified || {});
    const delegates = chamber === 'house' ? elect.delegates || [] : [];
    return `<details class="elections-disclosure usa-elect-120"${archival ? '' : ' open'}>
        <summary>제120대 ${chamber === 'house' ? '하원' : '상원'} 당선자 · ${archival ? '선거 결과 기록' : `${OPENING_DAY} 개원 예정`} · ${escapeHtml(elect.as_of)} 기준</summary>
        ${archival ? `<p class="elections-panel-note">${escapeHtml(elect.archival_note_ko || '')}</p>` : ''}
        <div class="usa-elect-summary">
            <div><span>보도 기준 구성</span><strong>${escapeHtml(counts(summary.composition_reported))}</strong></div>
            <div><span>주 인증만</span><strong>${escapeHtml(counts(summary.composition_certified_only) || '없음')}</strong></div>
            <div><span>다수당 전망</span><strong>${majority?.party ? `${escapeHtml(partyKo(majority.party))} ${majority.seats}석 / 과반 ${summary.majority_threshold}` : '과반 미확정'}</strong>
                <small>${escapeHtml(majority?.basis_ko || '')}${independents}</small></div>
        </div>
        <p class="elections-panel-note">선거 ${summary.seats_up}석 · ${statusLine}${summary.continuing_not_up ? ` · 비개선 ${escapeHtml(counts(summary.continuing_not_up))}` : ''}</p>
        ${counts(summary.flips_gained_by_party) ? `<p class="elections-panel-note">의석 탈환 ${escapeHtml(counts(summary.flips_gained_by_party))} · 낙선 현직 ${escapeHtml(counts(summary.incumbents_defeated_by_party).replaceAll('석', '명'))}</p>` : ''}
        ${summary.unresolved_seats?.length ? `<ul class="usa-elect-unresolved">${unresolvedHtml(summary.unresolved_seats, today)}</ul>` : ''}
        ${overdue.length ? `<p class="elections-panel-note">법정 인증 기한이 지났는데 공식 인증 페이지를 아직 확인하지 못한 주 ${overdue.length}곳: ${escapeHtml(overdue.map((row) => row.state).join(', '))}. 인증되지 않았다는 뜻은 아닙니다.</p>` : ''}
        ${unverified.length ? `<p class="elections-panel-note">보도상 인증됐으나 공식 URL 미확보: ${escapeHtml(unverified.join(', '))} (해당 의석은 AP 판정으로 표시)</p>` : ''}
        <details class="elections-disclosure"><summary>의석별 당선자 ${seats.length}석${delegates.length ? ` · 대의원 ${delegates.length}명` : ''}</summary>
            <div class="elections-disclosure-rows usa-elect-seats">${seats.map(seatRow).join('')}${delegates.map(delegateRow).join('')}</div>
        </details>
        <p class="elections-panel-note">${escapeHtml(elect.policy_ko || '')}</p>
    </details>`;
};
