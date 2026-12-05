import { escapeHtml, formatDate, personLinkHtml } from '../../ui.js';

const PARTY = { DEM: 'DEM', REP: 'GOP', IND: '무소속' };
const number = new Intl.NumberFormat('ko-KR');
const source = (label, url) => personLinkHtml(escapeHtml(label), /^https:\/\//i.test(url || '') ? url : '');
const candidate = (row) => escapeHtml([PARTY[row.party], row.name].filter(Boolean).join(' '));

export const callLine = (call, { linked = true } = {}) => {
    const evidence = linked ? source : escapeHtml;
    if (!call) return '';
    const authority = call.called_by?.join('·') || '선거 당국';
    if (call.status === 'runoff') {
        const when = call.runoff_date ? `${formatDate(call.runoff_date)} 결선` : '결선 투표';
        const matchup = (call.runoff_candidates || []).map(candidate).join(' · ');
        return `<small class="elections-media-call is-close">${evidence(when, call.source_url)}${matchup ? ` · ${matchup}` : ''}</small>`;
    }
    const certified = call.status === 'certified';
    const status = certified ? '주정부 인증' : call.next_step?.kind === 'certification' ? '승자 발표 · 주 인증 대기' : '승자 발표 · 인증 별도 확인';
    const next = call.next_step?.date ? ` · ${evidence(`${formatDate(call.next_step.date)} 인증 예정`, call.next_step.source_url)}` : '';
    const color = { DEM: 'is-dem', REP: 'is-gop', IND: 'is-ind' }[call.party] || '';
    return `<small class="elections-media-call ${color}">${candidate({ name: call.winner, party: call.party })} · ${evidence(`${authority} ${status}`, call.source_url)}${next}</small>`;
};

export const recountLine = (call, { linked = true } = {}) => {
    const evidence = linked ? source : escapeHtml;
    const recount = call?.recount;
    if (!recount) return '';
    const totals = recount.candidates.map((row) =>
        `${candidate(row)} ${number.format(row.votes)}표 (${escapeHtml(row.pct)}%)`).join(' · ');
    return `<small class="elections-official-count">${evidence(`${formatDate(recount.as_of)} 재검표`, recount.source_url)} · ${totals} · ${number.format(recount.margin_votes)}표 차</small>`;
};
