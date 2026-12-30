import { escapeHtml as e } from '../../ui.js';
import { sourceHref } from '../../data/israel-analysis.js?v=3';
import { daysUntil } from '../../data/israel-outlook.js';

const BASIS = { reported: '보도 확인', target: '연정 목표', calculated: '계산' };
const dday = (day, today) => { const n = daysUntil(day, today); return n > 0 ? `D-${n}` : n === 0 ? '오늘' : `${-n}일 지남`; };
const koDay = (day, approximate) => { const [y, m, d] = day.split('-').map(Number); return `${y}년 ${m}월 ${d}일${approximate ? '경' : ''}`; };

export const israelOutlookHtml = (d, today) => {
    if (!d) return '';
    const refs = (ids) => ids.map((id) => d.sources[id]).filter((s) => sourceHref(s?.url))
        .map((s) => `<a href="${e(sourceHref(s.url))}" target="_blank" rel="noopener noreferrer">${e(s.publisher_ko)} ↗</a>`).join(' · ');
    const next = d.timeline.find((row) => row.date >= today);
    const card = (label, day, note) => `<article><span>${label}</span><strong>${e(koDay(day))}</strong><small>${e(dday(day, today))} · ${note}</small></article>`;
    return `<section id="israel-breakup" class="israel-breakup" aria-labelledby="israel-breakup-title">
        <div class="israel-section-heading"><span>해산 위험과 일정 · ${e(d.reviewed_on)} 검토</span><h5 id="israel-breakup-title">이 정부, 언제 깨질 수 있나</h5></div>
        <div class="israel-government-summary israel-breakup-key">
            ${card('예산 통과 기한', d.deadline.budget_pass_by, '넘기면 자동 해산')}
            ${card('자동 해산일', d.deadline.dissolution_on, '별도 표결 없음')}
            ${card('그 경우 총선', d.deadline.election_on, '법 조항으로 계산')}
        </div>
        <p class="israel-breakup-rule">${e(d.deadline.rule_ko)} <span class="israel-source-line">${refs(d.deadline.source_ids)}</span></p>
        <h6 class="israel-breakup-sub">앞으로의 고비</h6>
        <ol class="israel-breakup-timeline">${d.timeline.map((row) => `<li data-kind="${e(row.kind)}"${row.date < today ? ' data-past' : ''}${row === next ? ' data-next' : ''}>
            <time datetime="${e(row.date)}">${e(koDay(row.date, row.approximate))}<b>${e(dday(row.date, today))}</b></time>
            <div><p class="israel-breakup-label"><strong>${e(row.label_ko)}</strong><span>${BASIS[row.date_basis]}</span>${row === next ? '<span class="israel-breakup-next">다음 고비</span>' : ''}</p><p>${e(row.note_ko)}</p><footer>${refs(row.source_ids)}</footer></div></li>`).join('')}</ol>
        <h6 class="israel-breakup-sub">깨지는 경로</h6>
        <div class="israel-breakup-routes">${d.routes.map((row) => `<article><header><h6>${e(row.name_ko)}</h6><span>${e(row.when_ko)}</span></header>
            <p class="israel-breakup-result">${e(row.result_ko)}</p><p><b>조건</b> ${e(row.needs_ko)}</p><p><b>현재</b> ${e(row.now_ko)}</p><footer>${refs(row.source_ids)}</footer></article>`).join('')}</div>
        <h6 class="israel-breakup-sub">버티게 하는 요인</h6>
        <div class="israel-breakup-routes" data-tone="hold">${d.stabilizers.map((row) => `<article><header><h6>${e(row.name_ko)}</h6></header><p>${e(row.note_ko)}</p><footer>${refs(row.source_ids)}</footer></article>`).join('')}</div>
        <p class="israel-data-note">${d.limitations_ko.map(e).join(' ')}</p>
    </section>`;
};
