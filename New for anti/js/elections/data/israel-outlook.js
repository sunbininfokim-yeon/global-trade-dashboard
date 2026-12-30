export const daysUntil = (day, today) => Math.round((Date.parse(day) - Date.parse(today)) / 86400000);
export const validateOutlook = (d, today) => {
    if (d == null) return;
    const fail = () => { throw new Error('이스라엘 해산 위험 일정 근거를 확인하지 못했습니다.'); };
    const day = (s) => typeof s === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(s) && Number.isFinite(Date.parse(s));
    if (d.schema !== 'israel_government_outlook_v1' || !day(d.reviewed_on) || d.reviewed_on > today
        || d.collapse_probability !== null || d.elections_called !== null || !d.sources || !d.deadline) fail();
    const refs = (row) => Array.isArray(row.source_ids) && row.source_ids.length && row.source_ids.every((id) => d.sources[id]);
    if (!refs(d.deadline) || !['budget_pass_by', 'dissolution_on', 'election_on'].every((key) => day(d.deadline[key]))) fail();
    for (const key of ['timeline', 'routes', 'stabilizers', 'no_confidence_votes']) if (!Array.isArray(d[key]) || !d[key].length || !d[key].every(refs)) fail();
    if (d.timeline.some((row) => !day(row.date) || !['reported', 'target', 'calculated'].includes(row.date_basis))) fail();
};
