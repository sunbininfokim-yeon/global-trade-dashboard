import { escapeHtml } from '../../ui.js';
import { orgBox, orgGrid } from './org-chart.js';
import { usaPoliticsNewsButton, usaPoliticsPersonSlot } from './usa-politics-news.js?v=ukr1';

export const ukraineSections = [
    ['국방·군 지휘부', 'military'], ['정보·보안기관', 'intelligence'], ['대통령실', 'executive'],
    ['의회·국방 감독', 'legislature'], ['주요 야당', 'factions'], ['대권 동향', 'presidential_watch'],
];

export const ukraineOfficeCards = (data, institution) => {
    if (institution === 'presidential') {
        const poll = data.presidential_watch;
        const cards = Object.entries(poll.people).map(([id, share]) => orgBox({
            ko: `가상 대선 1차 조사 ${share}%`,
            person: data.person_labels[id],
            personUrl: poll.url,
            action: usaPoliticsNewsButton('인물 관련 기사', { person: id }),
        }));
        return `<p class="elections-panel-note">Rating Group ${escapeHtml(poll.fieldwork)} 조사에서 상위 두 명을 표시합니다. 후보 등록이나 선거 일정은 조사에 포함되지 않습니다.</p>${orgGrid(cards)}`;
    }
    const scopes = {
        presidency: ['presidency'], defence: ['mod', 'afu', 'general_staff'],
        intelligence: ['hur', 'sbu'], parliament: ['committee'],
        opposition: ['european_solidarity', 'batkivshchyna', 'holos'],
    }[institution];
    if (!scopes) return '';
    const links = scopes.map((key) => {
        const { label } = data.executive_institutions[key];
        return usaPoliticsNewsButton(`${label} 발표`, { stream: 'policy', institution: key })
            + usaPoliticsNewsButton(`${label} 기사`, { institution: key });
    }).join('');
    const offices = Object.values(data.office_rosters).flatMap(({ offices, status }) => offices.map((row) => ({ ...row, status })))
        .filter((row) => row.institutions.some((key) => scopes.includes(key)));
    const cards = offices.map((row) => orgBox({
        ko: row.role,
        person: row.label,
        personUrl: row.source_url,
        note: row.status === 'ok' ? `명부 확인 ${row.evidence_date}`
            : `공개 근거 ${row.evidence_date} · ${row.status === 'stale' ? '현직 재확인 대기' : '공식 확인 자료'}`,
        action: usaPoliticsPersonSlot(row.name),
    }));
    if (institution === 'parliament') {
        cards.push(orgBox({
            ko: '의회 국가안보·국방·정보위원회',
            person: '위원회 공식 페이지',
            personUrl: data.executive_institutions.committee.official_url,
            action: usaPoliticsNewsButton('위원회 관련 발표', { stream: 'policy', institution: 'committee' }),
        }));
    }
    return `<div class="usa-politics-agency-links">${links}</div>
        ${cards.length ? orgGrid(cards) : '<p class="elections-panel-note">최근 확인된 공직자 자료가 없습니다.</p>'}`;
};
