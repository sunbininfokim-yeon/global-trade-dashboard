export const validateGovernment = (data, board, today) => {
    if (data == null) return;
    const fail=()=>{throw new Error('이스라엘 정부 구성의 단계·근거를 확인하지 못했습니다.');};
    const day=d=>typeof d==='string'&&/^\d{4}-\d{2}-\d{2}$/.test(d)&&Number.isFinite(Date.parse(d))&&new Date(d).toISOString().slice(0,10)===d;
    if(data.schema!=='israel_government_formation_v1'||data.cycle!==board.cycle||data.status!=='formation_announced'||data.review_status!=='reported'
        ||![data.reviewed_on,data.event_as_of,data.announcement_date,data.mandate_reported_date].every(day)
        ||data.reviewed_on>today||data.event_as_of>data.reviewed_on||data.announcement_date>data.event_as_of||data.mandate_reported_date>data.announcement_date
        ||['government_formed','sworn_in_date','plenum_notification_date','confidence_vote_date','confidence_deadline'].some(k=>data[k]!==null)
        ||data.confidence_vote?.status!=='awaiting_vote'||['for_votes','against_votes','abstentions'].some(k=>data.confidence_vote[k]!==null)
        ||!data.sources||!Array.isArray(data.factions)||!data.factions.length||!Array.isArray(data.support_roles)||!Array.isArray(data.next_steps))fail();
    const safe=url=>{try{const u=new URL(url);return u.protocol==='https:'&&!u.username&&!u.password;}catch{return false;}};
    if(Object.values(data.sources).some(s=>!safe(s.url)||typeof s.body_opened!=='boolean'||typeof s.evidence_eligible!=='boolean'
        ||!day(s.checked_on)||s.checked_on>data.reviewed_on||(s.evidence_eligible&&!s.body_opened)))fail();
    const refs=ids=>Array.isArray(ids)&&ids.length&&ids.every(id=>data.sources[id]?.body_opened&&data.sources[id]?.evidence_eligible);
    if(!refs(data.announcement_source_ids)||!refs(data.mandate_source_ids))fail();
    const known=new Set(board.lists.map(p=>p.id));
    if(new Set(data.factions.map(f=>f.id)).size!==data.factions.length)fail();
    const positive=n=>Number.isInteger(n)&&n>0&&n<=120;
    for(const f of data.factions){if(typeof f.id!=='string'||!f.id.startsWith('isr26:')||known.has(f.id)||!positive(f.reported_members)
        ||!f.electoral_list_refs?.length||f.electoral_list_refs.some(id=>!known.has(id))||!refs(f.source_ids))fail();}
    if(!positive(data.reported_base_members)||data.factions.reduce((s,f)=>s+f.reported_members,0)!==data.reported_base_members)fail();
    if(new Set(data.support_roles.map(r=>r.list_id)).size!==data.support_roles.length)fail();
    for(const r of data.support_roles){if(!known.has(r.list_id)||!['reported_external_support','possible_external_support','negotiating'].includes(r.role)||!positive(r.reported_members)||!refs(r.source_ids))fail();}
    if(data.next_steps.some(s=>s.date!==null||!refs(s.source_ids)))fail();
};
