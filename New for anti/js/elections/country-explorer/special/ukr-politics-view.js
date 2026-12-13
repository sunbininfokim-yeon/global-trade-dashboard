import { escapeHtml } from '../../ui.js';
import { orgBox, orgGrid } from './org-chart.js';
import { usaPoliticsNewsButton, usaPoliticsPersonSlot } from './usa-politics-news.js?v=ukr1';

export const ukraineSections = [
    ['국방·군 지휘부', 'military'], ['정보·보안기관', 'intelligence'], ['대통령실', 'executive'],
    ['의회·국방 감독', 'legislature'], ['주요 야당', 'factions'], ['대권 동향', 'presidential_watch'],
];

const dateTime = new Intl.DateTimeFormat('ko-KR', { timeZone: 'Asia/Seoul', dateStyle: 'short', timeStyle: 'short' });

const appointmentCheck = (data) => {
    if (!Number.isFinite(Date.parse(data.leadership_checked_at))) return '';
    const labels = { decrees: '대통령령', mod: '국방부 임명 발표', army: 'ArmyInform 임명 보도' };
    const states = { ok: '조회 완료', partial: '일부 확인', unavailable: '조회 제한' };
    const sources = Object.entries(data.appointment_sources || {})
        .map(([key, source]) => [labels[key], states[source.status]].filter(Boolean).join(' '));
    const checked = dateTime.format(new Date(data.leadership_checked_at));
    return `<p class="elections-panel-note">마지막 인사 확인 ${escapeHtml(checked)} · ${escapeHtml(sources.join(' · '))}</p>`;
};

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
        presidency: ['presidency'], defence: ['mod', 'afu', 'general_staff', 'land_forces'],
        intelligence: ['hur', 'sbu'], parliament: ['committee'],
        opposition: ['european_solidarity', 'batkivshchyna', 'holos'],
    }[institution];
    if (!scopes) return '';
    const links = scopes.filter((key) => data.executive_institutions[key]).map((key) => {
        const { label } = data.executive_institutions[key];
        return usaPoliticsNewsButton(`${label} 발표`, { stream: 'policy', institution: key })
            + usaPoliticsNewsButton(`${label} 기사`, { institution: key });
    }).join('');
    const rosters = Object.values(data.office_rosters);
    const offices = rosters.flatMap(({ offices, status, appointment_conflict }) => offices.map((row) => ({ ...row, status, appointment_conflict })))
        .filter((row) => row.institutions.some((key) => scopes.includes(key)));
    const cards = offices.map((row) => orgBox({
        ko: row.role + (row.acting ? ' 대행' : ''),
        person: row.label,
        personUrl: row.source_url,
        note: [
            row.evidence_kind ? `임면 발표 확인 ${row.evidence_date}`
                : row.status === 'ok' ? `명부 확인 ${row.evidence_date}` : `공개 근거 ${row.evidence_date}`,
            row.appointment_conflict ? '명부와 임면 발표 불일치'
                : row.status === 'stale' ? '현직 재확인 대기' : '',
        ].filter(Boolean).join(' · '),
        action: usaPoliticsPersonSlot(row.name),
    }));
    for (const { status, appointment } of rosters) {
        if (status === 'ended' && scopes.includes(appointment?.institution)) {
            cards.push(orgBox({
                ko: appointment.role,
                person: '후임 발표 대기',
                personUrl: appointment.url,
                note: `해임 효력일 ${appointment.effective_on}`,
            }));
        }
    }
    if (institution === 'parliament') {
        cards.push(orgBox({
            ko: '의회 국가안보·국방·정보위원회',
            person: '위원회 공식 페이지',
            personUrl: data.executive_institutions.committee.official_url,
            action: usaPoliticsNewsButton('위원회 관련 발표', { stream: 'policy', institution: 'committee' }),
        }));
    }
    return `${['defence', 'intelligence'].includes(institution) ? appointmentCheck(data) : ''}
        <div class="usa-politics-agency-links">${links}</div>
        ${cards.length ? orgGrid(cards) : '<p class="elections-panel-note">최근 확인된 공직자 자료가 없습니다.</p>'}`;
};
