import { escapeHtml } from '../../ui.js';
import { orgBox, orgGrid } from './org-chart.js?v=4';
import { usaPoliticsNewsButton, usaPoliticsPersonSlot } from './usa-politics-news.js?v=usgeo9';

const SECTIONS = {
    government: ['executive', 'cabinet'],
    kremlin: ['executive'],
    parliament: ['duma', 'council'],
    party_leadership: ['parties'],
    military_security: ['military', 'intelligence'],
};

export const russianOfficeCards = (data, institution) => {
    const groups = SECTIONS[institution] || [];
    const roster = data.office_rosters?.public;
    const available = roster?.offices || [];
    const found = groups.filter((group) => available.some((row) => row.group === group));
    if (!found.length) return '';
    return `
        <p class="elections-panel-note">공개 인사 근거와 직책별 재임 기록을 표시합니다.</p>
        ${found.map((group) => {
            const members = available.filter((row) => row.group === group);
            const boxes = members.map((row) => orgBox({
                ko: row.role,
                person: row.label,
                personUrl: row.source_url,
                note: row.evidence_date ? `명부 근거 ${row.evidence_date}` : '',
                action: usaPoliticsPersonSlot(row.name)
                    + usaPoliticsNewsButton('이 기관 기사', { institution: row.institutions[0] }),
            }));
            const label = escapeHtml(data.person_groups?.[group] || group);
            if (members.length > 12) {
                return `<details class="elections-disclosure"><summary>${label} ${members.length}명</summary>${orgGrid(boxes)}</details>`;
            }
            return `<h4 class="section-title">${label}</h4>${orgGrid(boxes)}`;
        }).join('')}
        ${data.appointment_documents_unavailable?.length
            ? '<p class="elections-panel-note">일부 임면 원문을 아직 확인하지 못했습니다.</p>' : ''}
    `;
};
